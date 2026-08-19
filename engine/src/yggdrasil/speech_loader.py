"""Carregador declarativo de falas por VNUM ``S``.

Endereçamento: ``S<world><continent><region><zone><entity>``
→ ``data/world/<world>/<continent>/<region>/<zone>/speeches.json``.

O carregador não interpreta texto, regras de comércio ou identidade de NPC:
cada mob apenas referencia uma fala pelo campo ``speech`` e os comandos
resolvem o conteúdo carregado em tempo de execução.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

log = logging.getLogger("yggdrasil.speech_loader")


class SpeechLoader:
    """Resolve registros de fala canônicos sem depender de textos hardcoded."""

    def __init__(self, data_root: Path) -> None:
        self.data_root = data_root
        self._cache: dict[str, dict[str, Any]] = {}

    def _vnum_to_path(self, vnum: str) -> Path | None:
        if len(vnum) < 13 or not vnum.startswith("S"):
            return None
        return self.data_root / "world" / vnum[1:3] / vnum[3:5] / vnum[5:7] / vnum[7:9] / "speeches.json"

    def get(self, vnum: str) -> dict[str, Any] | None:
        if vnum in self._cache:
            return self._cache[vnum]
        path = self._vnum_to_path(vnum)
        if path is None or not path.exists():
            return None
        try:
            with path.open(encoding="utf-8") as source:
                data = json.load(source)
        except (OSError, json.JSONDecodeError) as exc:
            log.error("falha ao ler %s: %s", path, exc)
            return None
        speech = data.get("speeches", {}).get(vnum)
        if isinstance(speech, dict):
            self._cache[vnum] = speech
            return speech
        return None
