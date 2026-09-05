"""Renomeia nodes que colidem com NPCs migrados.

Slice 3 (2026-09-05).

Bug pré-existente: nodes usavam VNUM `N<zone>0<XX>` (faixa baixa), e a
migração de NPCs do prefixo `M` para `N` causou colisão com nodes que
já estavam nessa faixa. O critério de canonicidade é: NPCs preservam
a faixa 001-030 (lore, autoridade, pivôs narrativos), nodes migram
para a faixa 0800-0899 (infraestrutura, sem lore).

Regras:
- N010101020001 (node) → N010101020801
- N010101020003 (node) → N010101020803
- N010101020004 (node) → N010101020804
- ... (mapeia cada dígito para +800)
- Mapeamento é determinístico: soma 800 ao entity.

Atualiza:
- nodes.json (vnum do blueprint)
- zone.json (vnum do spawn, mantendo type='node')

Idempotente. Dry-run por padrão.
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


def _node_vnum_to_new(vnum: str) -> str:
    """N010101020001 → N010101020801. Preserva prefixo, soma 800 ao entity."""
    if not vnum or vnum[0] != "N":
        raise ValueError(f"VNUM sem prefixo N: {vnum!r}")
    head = vnum[:-4]  # "N010101020"
    entity_str = vnum[-4:]  # "0001"
    entity = int(entity_str)
    new_entity = entity + NODE_OFFSET
    return f"{head}{new_entity:04d}"


def _find_collisions(data_root: Path) -> list[tuple[Path, str, str, str, str]]:
    """Retorna (zone_path, old_vnum, new_vnum, npc_name, node_name) para cada colisão."""
    collisions: list[tuple[Path, str, str, str, str]] = []
    # Itera 4 níveis: world/<w>/<c>/<r>/<z>/npcs.json
    for npcs_file in sorted((data_root / "world").rglob("npcs.json")):
        nodes_file = npcs_file.parent / "nodes.json"
        if not nodes_file.exists():
            continue
        try:
            npcs = json.loads(npcs_file.read_text(encoding="utf-8"))
            nodes = json.loads(nodes_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as e:
            print(f"  ! erro lendo {npcs_file.parent}: {e}", file=sys.stderr)
            continue
        npc_vnums = set((npcs.get("npcs") or {}).keys())
        for vnum, node in (nodes.get("nodes") or {}).items():
            if vnum in npc_vnums and isinstance(node, dict):
                new_v = _node_vnum_to_new(vnum)
                zone_path = npcs_file.parent.relative_to(data_root / "world").as_posix()
                collisions.append((
                    zone_path, vnum, new_v,
                    (npcs["npcs"][vnum].get("name") or {}).get("pt", "?"),
                    (node.get("name") or {}).get("pt", "?"),
                ))
    return collisions


def rename_dry_run(data_root: Path) -> int:
    collisions = _find_collisions(data_root)
    print(f"# Renomearia {len(collisions)} node(s) para faixa 0800+:")
    for zp, old, new, npc_name, node_name in collisions:
        print(f"  {old} -> {new}  [zone {zp}]  (colidia com NPC {npc_name!r}, node {node_name!r})")
    return len(collisions)


def rename_apply(data_root: Path) -> int:
    """Renomeia nodes + atualiza zone.json."""
    collisions = _find_collisions(data_root)
    if not collisions:
        print("# nenhuma colisão")
        return 0

    # Agrupa por zone_path
    by_zone: dict[str, list[tuple[str, str, str, str]]] = {}
    for zp, old, new, _, _ in collisions:
        by_zone.setdefault(zp, []).append((zp, old, new, ""))

    for zp, items in by_zone.items():
        zdir = data_root / "world" / zp
        nodes_file = zdir / "nodes.json"
        zone_file = zdir / "zone.json"

        # 1. nodes.json: renomeia key + vnum interno
        nodes_data = json.loads(nodes_file.read_text(encoding="utf-8"))
        nodes = nodes_data.get("nodes", {})
        for _, old, new, _ in items:
            if old in nodes and old != new:
                bp = nodes.pop(old)
                bp["vnum"] = new
                nodes[new] = bp
        _atomic_write(nodes_file, nodes_data)

        # 2. zone.json: atualiza APENAS spawns com type='node' (não toca
        # em spawns de NPC/MOB que possam ter o mesmo VNUM antigo).
        zone_data = json.loads(zone_file.read_text(encoding="utf-8"))
        old_set = {old for _, old, _, _ in items}
        renamed_in_zone = 0
        for entry in (zone_data.get("spawn") or []):
            if not isinstance(entry, dict):
                continue
            v = str(entry.get("vnum", ""))
            t = str(entry.get("type", ""))
            if v in old_set and t == "node":
                entry["vnum"] = _node_vnum_to_new(v)
                renamed_in_zone += 1
        _atomic_write(zone_file, zone_data)

        print(f"  renomeados em zone {zp}: {len(items)} node(s) blueprint, {renamed_in_zone} spawn(s) zone.json")

    return len(collisions)


def rename_verify(data_root: Path) -> int:
    """Verifica que não há mais colisão entre npcs e nodes."""
    collisions = _find_collisions(data_root)
    if collisions:
        print("# ERROS: ainda há colisões:", file=sys.stderr)
        for zp, old, new, npc_name, node_name in collisions:
            print(f"  {old} (zone {zp}) colide", file=sys.stderr)
        return 1
    print(f"# verify OK: 0 colisões")
    return 0


def _atomic_write(path: Path, payload: dict) -> None:
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".rename_", suffix=".json.tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
            f.write("\n")
        os.replace(tmp, path)
    except Exception:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Renomeia nodes que colidem com NPCs")
    p.add_argument("--data-root", type=Path, default=DEFAULT_DATA_ROOT)
    g = p.add_mutually_exclusive_group()
    g.add_argument("--dry-run", action="store_true", default=True)
    g.add_argument("--apply", action="store_true")
    g.add_argument("--verify", action="store_true")
    args = p.parse_args(argv)
    if args.verify:
        return rename_verify(args.data_root)
    if args.apply:
        n = rename_apply(args.data_root)
        return 0 if n >= 0 else 1
    rename_dry_run(args.data_root)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
