"""Corrige spawns de NPC que foram renomeados por engano pelo rename_node_vnums.

O bug: o `rename_node_vnums --apply` renomeou **todos** os spawns com
VNUM que estava em colisão, sem filtrar por type. Resultado: spawns de
NPC foram pra faixa 0800+ também, e spawns de node perderam a referência
(canônico NPC sumiu).

Este script reverte spawns de NPC e node que foram misturados.

Lógica:
- Para cada spawn com VNUM `N<zone>08<XX>` e type='npc':
  - Calcula o VNUM canônico (subtrai 800 do entity)
  - Verifica se existe um NPC com esse VNUM em npcs.json
  - Se sim, atualiza o vnum pro canônico
- Para cada spawn com VNUM `N<zone>0<YY>` e type='node' (YY entre 01-30):
  - Verifica se NÃO existe um node com esse VNUM em nodes.json
    (significa que o node foi renomeado)
  - Se não existir, pula (não há nada a fazer)

Idempotente.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

DEFAULT_DATA_ROOT = Path(__file__).resolve().parents[1] / "data"
NODE_OFFSET = 800


def _atomic_write(path: Path, payload: dict) -> None:
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".fix_", suffix=".json.tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
            f.write("\n")
        os.replace(tmp, path)
    except Exception:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def _canonize_npc_vnum(vnum: str) -> str:
    """N010101020801 → N010101020001. Subtrai 800 do entity."""
    if not vnum or vnum[0] != "N":
        return vnum
    head = vnum[:-4]
    entity = int(vnum[-4:])
    if entity < NODE_OFFSET:
        return vnum
    return f"{head}{entity - NODE_OFFSET:04d}"


def fix_dry_run(data_root: Path) -> int:
    """Mostra o que reverteria."""
    pending: list[tuple[Path, dict, str, str]] = []
    for zp_file in sorted((data_root / "world").rglob("zone.json")):
        try:
            zone_data = json.loads(zp_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as e:
            print(f"  ! erro lendo {zp_file}: {e}", file=sys.stderr)
            continue
        npcs_file = zp_file.parent / "npcs.json"
        if not npcs_file.exists():
            continue
        try:
            npcs = json.loads(npcs_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        npc_vnums = set((npcs.get("npcs") or {}).keys())
        for entry in (zone_data.get("spawn") or []):
            if not isinstance(entry, dict):
                continue
            v = str(entry.get("vnum", ""))
            t = str(entry.get("type", ""))
            if t != "npc":
                continue
            if not v.startswith("N"):
                continue
            canon = _canonize_npc_vnum(v)
            if canon == v:
                continue
            if canon not in npc_vnums:
                continue
            pending.append((zp_file, entry, v, canon))
    print(f"# Reverteria {len(pending)} spawn(s) de NPC (0800+ -> canonico):")
    for zp, entry, old, new in pending:
        rooms = entry.get("rooms", [])
        print(f"  {zp.relative_to(data_root)}: {old} -> {new}  rooms={rooms}")
    return len(pending)


def fix_apply(data_root: Path) -> int:
    pending: list[tuple[Path, dict, str, str]] = []
    files_changed: set[Path] = set()
    for zp_file in sorted((data_root / "world").rglob("zone.json")):
        try:
            zone_data = json.loads(zp_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as e:
            print(f"  ! erro lendo {zp_file}: {e}", file=sys.stderr)
            continue
        npcs_file = zp_file.parent / "npcs.json"
        if not npcs_file.exists():
            continue
        try:
            npcs = json.loads(npcs_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        npc_vnums = set((npcs.get("npcs") or {}).keys())
        changed = False
        for entry in (zone_data.get("spawn") or []):
            if not isinstance(entry, dict):
                continue
            v = str(entry.get("vnum", ""))
            t = str(entry.get("type", ""))
            if t != "npc" or not v.startswith("N"):
                continue
            canon = _canonize_npc_vnum(v)
            if canon == v:
                continue
            if canon not in npc_vnums:
                continue
            entry["vnum"] = canon
            changed = True
            pending.append((zp_file, entry, v, canon))
        if changed:
            _atomic_write(zp_file, zone_data)
            files_changed.add(zp_file)
    for zp in sorted(files_changed):
        print(f"  wrote {zp.relative_to(data_root)}")
    return len(pending)


def fix_verify(data_root: Path) -> int:
    """Verifica que não há spawn de NPC com VNUM >= 0800."""
    errors: list[str] = []
    for zp_file in sorted((data_root / "world").rglob("zone.json")):
        try:
            zone_data = json.loads(zp_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as e:
            errors.append(f"{zp_file}: {e}")
            continue
        for entry in (zone_data.get("spawn") or []):
            if not isinstance(entry, dict):
                continue
            v = str(entry.get("vnum", ""))
            t = str(entry.get("type", ""))
            if t != "npc" or not v.startswith("N"):
                continue
            entity = int(v[-4:]) if len(v) >= 4 else 0
            if entity >= NODE_OFFSET:
                errors.append(f"{zp_file}: spawn NPC {v} com entity >= {NODE_OFFSET} (canônico seria {v[:-4]}{entity - NODE_OFFSET:04d})")
    if errors:
        print("# ERROS:", file=sys.stderr)
        for e in errors:
            print(f"  - {e}", file=sys.stderr)
        return 1
    print("# verify OK: nenhum spawn de NPC com VNUM >= 0800")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Reverte spawns de NPC renomeados por engano")
    p.add_argument("--data-root", type=Path, default=DEFAULT_DATA_ROOT)
    g = p.add_mutually_exclusive_group()
    g.add_argument("--dry-run", action="store_true", default=True)
    g.add_argument("--apply", action="store_true")
    g.add_argument("--verify", action="store_true")
    args = p.parse_args(argv)
    if args.verify:
        return fix_verify(args.data_root)
    if args.apply:
        n = fix_apply(args.data_root)
        return 0 if n >= 0 else 1
    fix_dry_run(args.data_root)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
