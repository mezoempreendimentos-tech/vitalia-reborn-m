"""Remove NPCs migrados do mobs.json.

Slice 3 (2026-09-05).

Bug pré-existente: o `migrate_npc_vnums --apply` copiou NPCs de mobs.json
pra npcs.json, mas não removeu do mobs.json. Resultado: mob_loader.get()
retorna o MOB antigo (com `is_npc: true` legado) sem os campos novos
(`is_attackable`, `kind`).

Este script é o fix: para cada mob em mobs.json que está em npcs.json
com kind='npc', remove do mobs.json. Idempotente.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

DEFAULT_DATA_ROOT = Path(__file__).resolve().parents[1] / "data"


def _load_npc_n_vnums(data_root: Path) -> set[str]:
    """VNUMs N (canônicos) de NPCs em npcs.json."""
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


def _n_to_m(vnum: str) -> str:
    if not vnum or vnum[0] != "N":
        return vnum
    return "M" + vnum[1:]


def _load_mob_vnums_to_purge(data_root: Path) -> set[str]:
    """VNUMs M que estão em mobs.json E têm equivalente N (NPC) em npcs.json."""
    n_vnums = _load_npc_n_vnums(data_root)
    m_targets = {_n_to_m(v) for v in n_vnums}
    out: set[str] = set()
    for p in (data_root / "world").rglob("mobs.json"):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as e:
            print(f"  ! erro lendo {p}: {e}", file=sys.stderr)
            continue
        for vnum in (data.get("mobs") or {}):
            if vnum in m_targets:
                out.add(vnum)
    return out


def _atomic_write(path: Path, payload: dict) -> None:
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".purge_", suffix=".json.tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
            f.write("\n")
        os.replace(tmp, path)
    except Exception:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def purge_dry_run(data_root: Path) -> int:
    mob_vnums = _load_mob_vnums_to_purge(data_root)
    pending: list[tuple[Path, list[str]]] = []
    for p in sorted((data_root / "world").rglob("mobs.json")):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as e:
            print(f"  ! erro lendo {p}: {e}", file=sys.stderr)
            continue
        mobs = data.get("mobs", {})
        removals = [v for v in mobs if v in mob_vnums]
        if removals:
            pending.append((p, removals))
    print(f"# Removeria {sum(len(r) for _, r in pending)} mob(s) que sao NPC:")
    for p, removals in pending:
        for v in removals:
            print(f"  {p.relative_to(data_root)}: {v}")
    return len(pending)


def purge_apply(data_root: Path) -> int:
    mob_vnums = _load_mob_vnums_to_purge(data_root)
    removed = 0
    for p in sorted((data_root / "world").rglob("mobs.json")):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as e:
            print(f"  ! erro lendo {p}: {e}", file=sys.stderr)
            continue
        mobs = data.get("mobs", {})
        before = len(mobs)
        mobs = {k: v for k, v in mobs.items() if k not in mob_vnums}
        if len(mobs) < before:
            data["mobs"] = mobs
            _atomic_write(p, data)
            print(f"  wrote {p.relative_to(data_root)} (removeu {before - len(mobs)} NPC(s))")
            removed += before - len(mobs)
    return removed


def purge_verify(data_root: Path) -> int:
    mob_vnums = _load_mob_vnums_to_purge(data_root)
    errors: list[str] = []
    for p in sorted((data_root / "world").rglob("mobs.json")):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as e:
            errors.append(f"{p}: {e}")
            continue
        for v in (data.get("mobs") or {}):
            if v in mob_vnums:
                errors.append(f"{p}: {v} ainda em mobs.json (já é NPC)")
    if errors:
        print("# ERROS:", file=sys.stderr)
        for e in errors:
            print(f"  - {e}", file=sys.stderr)
        return 1
    print(f"# verify OK: nenhum NPC duplicado em mobs.json")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Remove NPCs migrados do mobs.json")
    p.add_argument("--data-root", type=Path, default=DEFAULT_DATA_ROOT)
    g = p.add_mutually_exclusive_group()
    g.add_argument("--dry-run", action="store_true", default=True)
    g.add_argument("--apply", action="store_true")
    g.add_argument("--verify", action="store_true")
    args = p.parse_args(argv)
    if args.verify:
        return purge_verify(args.data_root)
    if args.apply:
        n = purge_apply(args.data_root)
        print(f"# removidos: {n}")
        return 0
    purge_dry_run(args.data_root)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
