"""Gera as vinte zonas iniciais de Aethernus a partir da matriz canônica.

O script é idempotente e não toca na zona 01/01/01/01 (Limbo), reservada
exclusivamente para testes. Cada zona recebe quatro salas, um item, um recurso,
um encontro e uma ligação bidirecional com a zona seguinte.
"""
from __future__ import annotations

import json
from pathlib import Path


DATA_ROOT = Path(__file__).resolve().parents[1] / "engine" / "data" / "world"
WORLD = "01"
ROOT = DATA_ROOT / WORLD

ZONES = [
    ("02", "01", "01", "Porta Calcinada", "Calcinated Gate", "ruins", "A primeira cidade sobreviveu ao fogo, mas suas pedras ainda lembram cada nome que perdeu."),
    ("02", "01", "02", "Mercado das Lanternas", "Lantern Market", "urban", "Mercadores trocam mapas, rumores e promessas sob lanternas que não apagam."),
    ("02", "01", "03", "Jardins de Aster", "Aster Gardens", "garden", "Muros vivos protegem sementes que só germinam quando alguém esquece o próprio medo."),
    ("02", "01", "04", "Pedreira de Vidro", "Glass Quarry", "quarry", "A rocha translúcida canta quando os cinzéis acertam a veia certa."),
    ("02", "01", "05", "Pântano de Sal", "Salt Marsh", "marsh", "Água rasa, sal negro e vozes que oferecem atalhos caros demais."),
    ("02", "02", "01", "Bosque de Vellum", "Vellum Grove", "forest", "As folhas carregam inscrições que se reorganizam com o vento."),
    ("02", "02", "02", "Mosteiro do Sino Partido", "Broken Bell Monastery", "monastery", "Um sino rachado marca horas que não pertencem ao mesmo dia."),
    ("02", "02", "03", "Ravina das Pontes Mortas", "Deadbridge Ravine", "ravine", "Pontes de corda conduzem a margens que tentam se afastar."),
    ("02", "02", "04", "Vila de Ferrugem", "Rust Village", "industrial", "Toda porta tem a mesma chave, mas ninguém admite onde ela está."),
    ("02", "02", "05", "Campos de Íris Cinzenta", "Grey Iris Fields", "plains", "Flores pálidas viram o rosto para quem carrega um segredo útil."),
    ("03", "01", "01", "Estação Abandonada", "Abandoned Station", "rail", "Trilhos enterrados apontam para partidas que foram adiadas por séculos."),
    ("03", "01", "02", "Catedral Submersa", "Sunken Cathedral", "flooded", "A nave de pedra respira em bolhas lentas e guarda um altar sem santos."),
    ("03", "01", "03", "Deserto das Agulhas", "Needle Desert", "desert", "Torres finas perfuram o céu e projetam sombras que chegam antes de você."),
    ("03", "01", "04", "Fenda do Trovão", "Thunder Rift", "storm", "Cada trovão abre por instantes um caminho que não estava ali."),
    ("03", "01", "05", "Arquivo de Osso", "Bone Archive", "catacomb", "Estantes esculpidas guardam memórias em falanges cuidadosamente catalogadas."),
    ("03", "02", "01", "Porto de Nhal", "Nhal Harbor", "coast", "Navios sem bandeira atracam apenas quando a maré apaga seus rastros."),
    ("03", "02", "02", "Floresta de Cobre", "Copperwood", "forest", "Troncos metálicos rangem nomes de viajantes que jamais voltaram."),
    ("03", "02", "03", "Observatório de Vael", "Vael Observatory", "mountain", "Lentes antigas observam as luas como se elas fossem observadoras em retorno."),
    ("03", "02", "04", "Cripta das Marés", "Tide Crypt", "coast", "As sepulturas só abrem quando o mar decide contar uma verdade."),
    ("03", "02", "05", "Coroa de Khar", "Crown of Khar", "volcanic", "No topo do mundo conhecido, a pedra quente espera quem quiser definir o próximo reino."),
]


def dump(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def vnum(prefix: str, continent: str, region: str, zone: str, serial: int) -> str:
    return f"{prefix}{WORLD}{continent}{region}{zone}{serial:04d}"


def room_payload(zone_path: str, zone_pt: str, zone_en: str, biome: str, lore: str, base: str, previous: str | None, following: str | None) -> dict:
    rooms = {}
    room_names = ("Limiar", "Caminho Interior", "Santuário Velado", "Saída Distante")
    for serial, room_name in enumerate(room_names, start=1):
        room_vnum = f"R{base}{serial:04d}"
        exits: dict[str, str] = {}
        if serial < 4:
            exits["east"] = f"R{base}{serial + 1:04d}"
        if serial > 1:
            exits["west"] = f"R{base}{serial - 1:04d}"
        if serial == 1 and previous:
            exits["south"] = previous
        if serial == 4 and following:
            exits["north"] = following
        rooms[room_vnum] = {
            "vnum": room_vnum,
            "name": {"pt": f"{room_name} — {zone_pt}", "en": f"{room_name} — {zone_en}"},
            "description": {"pt": f"{lore} Este é o {room_name.lower()} de {zone_pt}.", "en": f"{lore} This is the {room_name.lower()} of {zone_en}."},
            "exits": exits,
            "components": {"Environment": {"light": "dim" if biome not in {"desert", "plains"} else "bright", "weather": "dynamic", "terrain": biome}},
        }
    return {"zone_path": zone_path, "zone_name": {"pt": zone_pt, "en": zone_en}, "rooms": rooms}


def main() -> None:
    manifest = {"version": 1, "limbo": "01/01/01/01", "zones": []}
    for index, (continent, region, zone, name_pt, name_en, biome, lore) in enumerate(ZONES):
        zone_path = f"{WORLD}/{continent}/{region}/{zone}"
        base = f"{WORLD}{continent}{region}{zone}"
        previous = f"R{WORLD}{ZONES[index - 1][0]}{ZONES[index - 1][1]}{ZONES[index - 1][2]}0004" if index else None
        following = f"R{WORLD}{ZONES[index + 1][0]}{ZONES[index + 1][1]}{ZONES[index + 1][2]}0001" if index < len(ZONES) - 1 else None
        root = ROOT / continent / region / zone
        dump(root / "rooms.json", room_payload(zone_path, name_pt, name_en, biome, lore, base, previous, following))
        dump(root / "zone.json", {
            "zone_path": zone_path,
            "zone_name": {"pt": name_pt, "en": name_en},
            "zone_description": {"pt": lore, "en": lore},
            "spawn_rules": {"respawn_check_interval_seconds": 60, "max_entities_per_room": 8},
            "spawn": [
                {"vnum": f"M{base}0001", "type": "mob", "rooms": [f"R{base}0003"], "qty": 1, "respawn_ticks": 45},
                {"vnum": f"N{base}0001", "type": "node", "rooms": [f"R{base}0002"], "qty": 1},
            ],
        })
        dump(root / "objects.json", {"objects": {f"O{base}0001": {"vnum": f"O{base}0001", "name": {"pt": f"Relíquia de {name_pt}", "en": f"Relic of {name_en}"}, "description": {"pt": lore, "en": lore}, "category": "lore", "weight": 1, "value": 8 + index, "stackable": False}}})
        dump(root / "materials.json", {"materials": {f"T{base}0001": {"vnum": f"T{base}0001", "name": {"pt": f"Essência de {name_pt}", "en": f"Essence of {name_en}"}, "category": "resource", "quality": 1 + index // 5, "weight": 1, "value": 4 + index, "stackable": True}}})
        dump(root / "nodes.json", {"nodes": {f"N{base}0001": {"vnum": f"N{base}0001", "room": f"R{base}0002", "name": {"pt": f"Veio de {name_pt}", "en": f"{name_en} vein"}, "kind": "resource", "resource": f"T{base}0001", "max_resource": 8, "current_resource": 8}}})
        dump(root / "mobs.json", {"mobs": {f"M{base}0001": {"vnum": f"M{base}0001", "room": f"R{base}0003", "name": {"pt": f"Guardião de {name_pt}", "en": f"Guardian of {name_en}"}, "level": 1 + index, "health": 40 + index * 8, "xp": 8 + index * 3, "aggressive": False}}})
        manifest["zones"].append({"id": index + 1, "path": zone_path, "vnum_base": base, "name": name_pt, "biome": biome, "entry": f"R{base}0001", "exit": f"R{base}0004"})
    dump(DATA_ROOT / "world_manifest.json", manifest)
    print(f"generated {len(ZONES)} zones under {ROOT}")


if __name__ == "__main__":
    main()
