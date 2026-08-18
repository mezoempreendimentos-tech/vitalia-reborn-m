"""RoomLoader — carrega definições de sala do filesystem (data/).

Endereçamento derivável da VNUM: R<world><continent><region><zone><entity>
→ path: <data_root>/world/<world>/<continent>/<region>/<zone>/rooms.json
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from shared.live_state import load_json

log = logging.getLogger("yggdrasil.room_loader")


class RoomLoader:
    """Carrega salas a partir do data/."""

    def __init__(self, data_root: Path) -> None:
        self.data_root = data_root
        self._cache: dict[str, dict[str, Any]] = {}
        self._zone_cache: dict[str, dict[str, Any]] = {}

    def _vnum_to_path(self, vnum: str) -> Path | None:
        """Deriva o path do arquivo JSON a partir da VNUM."""
        if len(vnum) < 13:  # 1 letra + 12 dígitos
            return None
        if vnum[0] not in "R":  # v0.1 só rooms
            return None
        # R 01 01 01 01 0001 → world/01/01/01/01/rooms.json
        world = vnum[1:3]
        continent = vnum[3:5]
        region = vnum[5:7]
        zone = vnum[7:9]
        return self.data_root / "world" / world / continent / region / zone / "rooms.json"

    def get(self, vnum: str) -> dict[str, Any] | None:
        """Retorna a definição da sala pela VNUM, ou None."""
        if vnum in self._cache:
            return self._cache[vnum]
        path = self._vnum_to_path(vnum)
        if path is None or not path.exists():
            return None
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, json.JSONDecodeError) as e:
            log.error("falha ao ler %s: %s", path, e)
            return None
        rooms = data.get("rooms", {})
        room = rooms.get(vnum)
        if room is not None:
            self._cache[vnum] = room
        return room

    def zone_for_room(self, room_vnum: str) -> dict[str, Any] | None:
        """Retorna o manifesto da zona à qual uma sala declarada pertence."""
        rooms_path = self._vnum_to_path(room_vnum)
        if rooms_path is None:
            return None
        zone_path = rooms_path.with_name("zone.json")
        cache_key = str(zone_path)
        if cache_key in self._zone_cache:
            return self._zone_cache[cache_key]
        if not zone_path.exists():
            return None
        try:
            with open(zone_path, encoding="utf-8") as handle:
                zone = json.load(handle)
        except (OSError, json.JSONDecodeError) as exc:
            log.error("falha ao ler manifesto de zona %s: %s", zone_path, exc)
            return None
        if isinstance(zone, dict):
            self._zone_cache[cache_key] = zone
            return zone
        return None

    def location_context(self, room_vnum: str) -> dict[str, Any]:
        """Resolve a hierarquia espacial declarada de uma sala.

        A VNUM continua sendo o endereço técnico. Esta projeção reúne somente
        os metadados que o jogador precisa para se orientar no terminal:
        continente, região, zona, distrito e sala. O distrito pode ser
        declarado pela sala; Valedouro também preserva seus seis setores
        urbanos históricos como um fallback determinístico.
        """
        room = self.get(room_vnum) or {}
        zone = self.zone_for_room(room_vnum) or {}
        lore = room.get("components", {}).get("Lore", {})
        if not isinstance(lore, dict):
            lore = {}
        zone_path = str(zone.get("zone_path", ""))
        return {
            "room_id": room_vnum,
            "room_name": room.get("name", {}),
            "zone_id": zone_path,
            "zone_name": zone.get("zone_name", {}),
            "continent_name": lore.get("continent", "Continente desconhecido"),
            "region_name": lore.get("region", zone.get("region", "Região desconhecida")),
            "district_name": room.get("district") or self._district_for_room(room_vnum, zone_path, zone),
        }

    @staticmethod
    def _district_for_room(room_vnum: str, zone_path: str, zone: dict[str, Any]) -> str:
        """Fornece um distrito legível quando a sala ainda não o declara."""
        if zone_path == "01/01/01/02" and room_vnum[-4:].isdigit():
            districts = (
                "Dique de Valedouro",
                "Mercado das Convergências",
                "Bairro dos Ofícios",
                "Muralhas de Vigília",
                "Docas do Vale",
                "Baixo Valedouro",
            )
            index = min(5, max(0, (int(room_vnum[-4:]) - 1) // 8))
            return districts[index]
        microclimate = str(zone.get("microclimate", "")).replace("_", " ").strip()
        return microclimate.title() if microclimate else "Distrito da zona"

    def is_available(self, vnum: str) -> bool:
        """Retorna se uma sala declarada já pode ser acessada no mundo vivo.

        Salas de obras possuem VNUM estável desde a geração do mapa, mas ficam
        inacessíveis até que o projeto correspondente seja concluído. Isso evita
        criar VNUMs em runtime e, ao mesmo tempo, torna a expansão da cidade
        perceptível no movimento real.
        """
        room = self.get(vnum)
        if room is None:
            return False
        project_key = room.get("requires_project")
        if not project_key:
            return True
        state = load_json("citadel/sarn.json", {})
        project = state.get("projects", {}).get(str(project_key), {}) if isinstance(state, dict) else {}
        return project.get("status") == "complete"

    def access_status(
        self,
        vnum: str,
        *,
        phase: str | None = None,
        unlocked: set[str] | None = None,
        reputation: dict[str, int] | None = None,
        civic_state: dict[str, Any] | None = None,
    ) -> tuple[bool, str]:
        """Resolve acesso contextual a uma sala sem esconder seu VNUM canônico.

        Obras são globais; senhas são descobertas por sessão; reputação vem de
        Týr; decisões persistidas vêm de Citadel; e passagens de Kairós dependem
        do período atual. Esse ponto único mantém movimento, look, fuga e
        pathfinding coerentes, inclusive quando novas cidades usarem o mesmo
        contrato declarativo.
        """
        if not self.is_available(vnum):
            return False, self.unavailable_reason(vnum)
        room = self.get(vnum) or {}
        access = room.get("access", {})
        if not isinstance(access, dict):
            return True, ""
        if access.get("kind") == "passphrase" and vnum not in (unlocked or set()):
            return False, "Uma pedra sem fecho não cede a força; talvez ela espere uma frase certa."
        faction = access.get("faction")
        minimum = access.get("reputation_min")
        if faction and minimum is not None:
            standing = int((reputation or {}).get(str(faction), 0))
            if standing < int(minimum):
                return False, "O selo da passagem não reconhece serviço suficiente à facção que a guarda."
        policy = access.get("civic_policy")
        if policy:
            state = civic_state if isinstance(civic_state, dict) else load_json("citadel/sarn.json", {})
            active_policy = state.get("policy", {}).get("priority") if isinstance(state, dict) else None
            if active_policy != policy:
                return False, "O jardim ainda não recebeu a decisão que a Câmara precisa sustentar."
        allowed = access.get("time_phases")
        if isinstance(allowed, list) and (phase not in allowed):
            label = {"dawn": "aurora", "day": "dia", "dusk": "crepúsculo", "night": "noite"}
            needed = " ou ".join(label.get(str(value), str(value)) for value in allowed)
            return False, f"A passagem só se mostra durante {needed}."
        return True, ""

    def unavailable_reason(self, vnum: str) -> str:
        room = self.get(vnum) or {}
        project_key = room.get("requires_project")
        if project_key:
            return "A passagem ainda está fechada: a obra urbana correspondente não foi concluída."
        return "Esse caminho não está disponível."

    def available_exits(self, room: dict[str, Any]) -> dict[str, str]:
        """Filtra saídas que apontam para fundações urbanas ainda indisponíveis."""
        return {
            direction: target
            for direction, target in room.get("exits", {}).items()
            if self.is_available(target)
        }
