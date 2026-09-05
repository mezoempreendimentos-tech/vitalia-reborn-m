"""Atualiza zone.json: vnum M<...> → N<...> + type 'mob' → 'npc' para NPCs.

Slice 3 (2026-09-05).

Lê cada zone.json, varre o array ``spawn`` e para cada entrada:
- Se o VNUM começa com 'M' e o NPC correspondente existe em npcs.json
  (imortal, tem kind='npc'), então:
  - vnum: M... → N...
  - type: 'mob' → 'npc'

Idempotente: rodar 2x não duplica. Dry-run por padrão. Use --apply.

NÃO mexe em spawns de mob (que continuam com type='mob' e prefixo M).
NÃO mexe em spawns de node (type='node', VNUM começa com N — mas é o N
do NpcLoader, não! node VNUM começa com 'N' também! Ver abaixo.)

Espera, há ambiguidade no prefixo 'N'? Não:
- NPC: N<world><continent><region><zone><entity> → N010101020003
- Node: N<world><continent><region><zone><entity> → N010101010001

Ambos começam com 'N'. O ZoneManifest distingue por ``type``. O critério
correto aqui é o VNUM estar em npcs.json (kind='npc') — se sim, é NPC.
Se não, é node.

Uso:
    python engine/scripts/update_zone_spawns.py
    python engine/scripts/update_zone_spawns.py --apply
    python engine/scripts/update_zone_spawns.py --verify
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

DEFAULT_DATA_ROOT = Path(__file__).resolve().parents[1] / "data"


def _load_npc_vnums(data_root: Path) -> set[str]:
    """VNUMs que existem em npcs.json como NPC (kind='npc')."""
    out: set[str] = set()
    for p in (data_root / "world").rglob("npcs.json"):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as e:
            print(f"  ! erro lendo {p}: {e}", file=sys.stderr)
            continue
        for vnum, npc in (data.get("npcs") or {}).items():
            if isinstance(npc, dict) and npc.get("kind") == "npc":
                out.add(vnum)
    return out


def _m_to_n(vnum: str) -> str:
    if not vnum or vnum[0] != "M":
        raise ValueError(f"VNUM sem prefixo M: {vnum!r}")
    return "N" + vnum[1:]


def update_dry_run(data_root: Path) -> int:
    npc_vnums = _load_npc_vnums(data_root)
    pending: list[tuple[Path, dict, str, str]] = []
    for zp in sorted((data_root / "world").rglob("zone.json")):
        try:
            data = json.loads(zp.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as e:
            print(f"  ! erro lendo {zp}: {e}", file=sys.stderr)
            continue
        for entry in (data.get("spawn") or []):
            if not isinstance(entry, dict):
                continue
            vnum = str(entry.get("vnum", ""))
            type_ = str(entry.get("type", ""))
            if not vnum.startswith("M"):
                continue  # mob/obj/node de prefixo diferente
            new_vnum = _m_to_n(vnum)
            if new_vnum not in npc_vnums:
                continue  # não é NPC; ignora
            if entry.get("vnum") == new_vnum and type_ == "npc":
                continue  # já migrado
            pending.append((zp, entry, vnum, new_vnum))

    print(f"# Atualizaria {len(pending)} spawn(s) em zone.json:")
    for zp, entry, old, new in pending:
        rooms = entry.get("rooms", [])
        print(f"  {zp.relative_to(data_root)}: {old} -> {new}  rooms={rooms}")
    return len(pending)


def update_apply(data_root: Path) -> int:
    npc_vnums = _load_npc_vnums(data_root)
    changed_files: set[Path] = set()
    migrated = 0
    for zp in sorted((data_root / "world").rglob("zone.json")):
        try:
            data = json.loads(zp.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as e:
            print(f"  ! erro lendo {zp}: {e}", file=sys.stderr)
            continue
        changed = False
        for entry in (data.get("spawn") or []):
            if not isinstance(entry, dict):
                continue
            vnum = str(entry.get("vnum", ""))
            type_ = str(entry.get("type", ""))
            if not vnum.startswith("M"):
                continue
            new_vnum = _m_to_n(vnum)
            if new_vnum not in npc_vnums:
                continue
            if entry.get("vnum") != new_vnum:
                entry["vnum"] = new_vnum
                changed = True
            if type_ != "npc":
                entry["type"] = "npc"
                changed = True
            migrated += 1
        if changed:
            # Atomic write
            import os
            import tempfile
            fd, tmp = tempfile.mkstemp(
                dir=str(zp.parent), prefix=".zone_", suffix=".json.tmp"
            )
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)
                    f.write("\n")
                os.replace(tmp, zp)
            except Exception:
                if os.path.exists(tmp):
                    os.unlink(tmp)
                raise
            changed_files.add(zp)
    for zp in sorted(changed_files):
        print(f"  wrote {zp.relative_to(data_root)}")
    print(f"# migrados: {migrated}, files alterados: {len(changed_files)}")
    return migrated


def update_verify(data_root: Path) -> int:
    """Verifica consistência: nenhum spawn de NPC aponta para M-VNUM."""
    npc_vnums = _load_npc_vnums(data_root)
    errors: list[str] = []
    spawns_total = 0
    spawns_npc = 0
    for zp in sorted((data_root / "world").rglob("zone.json")):
        try:
            data = json.loads(zp.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as e:
            errors.append(f"{zp}: {e}")
            continue
        for entry in (data.get("spawn") or []):
            if not isinstance(entry, dict):
                continue
            spawns_total += 1
            vnum = str(entry.get("vnum", ""))
            type_ = str(entry.get("type", ""))
            if vnum in npc_vnums:
                spawns_npc += 1
                if type_ != "npc":
                    errors.append(f"{zp}: NPC {vnum} com type={type_!r}")
                if vnum.startswith("M"):
                    errors.append(f"{zp}: NPC {vnum} ainda com prefixo M")
            # mob-hostil-que-era-NPC não é um problema aqui: a checagem
            # fica em _is_npc (no migrate_npc_vnums).
    if errors:
        print("# ERROS:", file=sys.stderr)
        for e in errors:
            print(f"  - {e}", file=sys.stderr)
        return 1
    print(f"# verify OK: {spawns_npc} spawn(s) NPC, {spawns_total} spawn(s) total")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Atualiza zone.json: M→N + type mob→npc")
    p.add_argument("--data-root", type=Path, default=DEFAULT_DATA_ROOT,
                   help=f"Raiz do data/ (default: {DEFAULT_DATA_ROOT})")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--dry-run", action="store_true", default=True)
    g.add_argument("--apply", action="store_true")
    g.add_argument("--verify", action="store_true")
    args = p.parse_args(argv)
    if args.verify:
        return update_verify(args.data_root)
    if args.apply:
        n = update_apply(args.data_root)
        return 0 if n >= 0 else 1
    update_dry_run(args.data_root)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
