"""Re-migra NPC de prefixo N para P. Reverte nodes renomeados.

Slice 3 (2026-09-05) — re-migracao apos CAGOU (colisao N<->Node).

Problema: NPC foi migrado para VNUM `N<...>`, que colidia com
node (tambem `N<...>`). O fix correto: NPC vai pra `P<...>`
(P=Person/Personagem), nodes voltam pro canonico `N<...>`.

Esta script faz:
1. Reverte 25 nodes renomeados (faixa 0800+ -> canonico 0001-0030).
2. Re-migra 43 NPCs: VNUM N<...> -> P<...> em npcs.json.
3. Reverte 25 nodes.json onde os VNUMs foram renomeados (voltam).
4. Atualiza zone.json: spawns NPC de N<...> -> P<...> (nodes preservados).
5. Reverte alias M_TO_N (NPC nao precisa — ja tem P proprio).

Idempotente.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
from pathlib import Path

DEFAULT_DATA_ROOT = Path(__file__).resolve().parents[1] / "data"
NODE_OFFSET = 800


def _n_to_p(vnum: str) -> str:
    """N<...> -> P<...>"""
    if not vnum or vnum[0] != "N":
        return vnum
    return "P" + vnum[1:]


def _p_to_n(vnum: str) -> str:
    """P<...> -> N<...>"""
    if not vnum or vnum[0] != "P":
        return vnum
    return "N" + vnum[1:]


def _atomic_write(path: Path, payload: dict) -> None:
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".remig_", suffix=".json.tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
            f.write("\n")
        os.replace(tmp, path)
    except Exception:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def remigrate_dry_run(data_root: Path) -> int:
    """Conta o que faria, sem tocar em disco."""
    n_revert_nodes = 0
    n_remig_npcs = 0
    n_revert_npc_spawns = 0
    for p in sorted((data_root / "world").rglob("npcs.json")):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        npcs = data.get("npcs") or {}
        for v in list(npcs.keys()):
            if v.startswith("N"):
                n_remig_npcs += 1
    for p in sorted((data_root / "world").rglob("nodes.json")):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        nodes = data.get("nodes") or {}
        for v in list(nodes.keys()):
            if v.startswith("N") and len(v) >= 13 and int(v[-4:]) >= NODE_OFFSET:
                n_revert_nodes += 1
    for p in sorted((data_root / "world").rglob("zone.json")):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        for entry in (data.get("spawn") or []):
            if not isinstance(entry, dict):
                continue
            v = str(entry.get("vnum", ""))
            t = str(entry.get("type", ""))
            if t == "npc" and v.startswith("N"):
                n_revert_npc_spawns += 1
    print(f"# Re-migracao proposta:")
    print(f"  NPCs N<...> -> P<...>: {n_remig_npcs}")
    print(f"  Nodes revertidos (faixa 0800+ -> canonico): {n_revert_nodes}")
    print(f"  Spawns NPC revertidos: {n_revert_npc_spawns}")
    return n_remig_npcs + n_revert_nodes + n_revert_npc_spawns


def remigrate_apply(data_root: Path) -> int:
    total = 0
    # 1. Re-migrar npcs.json: N<...> -> P<...>
    for p in sorted((data_root / "world").rglob("npcs.json")):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as e:
            print(f"  ! erro lendo {p}: {e}", file=sys.stderr)
            continue
        npcs = data.get("npcs") or {}
        changed = False
        for old in list(npcs.keys()):
            if old.startswith("N"):
                new = _n_to_p(old)
                bp = npcs.pop(old)
                bp["vnum"] = new
                npcs[new] = bp
                changed = True
                total += 1
        if changed:
            _atomic_write(p, data)
            print(f"  wrote {p.relative_to(data_root)} (NPCs N->P)")
    # 2. Reverter nodes renomeados: P<...> com entity >= 800 -> N<...> canonico
    for p in sorted((data_root / "world").rglob("nodes.json")):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as e:
            print(f"  ! erro lendo {p}: {e}", file=sys.stderr)
            continue
        nodes = data.get("nodes") or {}
        changed = False
        for old in list(nodes.keys()):
            if not old.startswith("N"):
                continue
            if int(old[-4:]) < NODE_OFFSET:
                continue
            # old = N<zone>08<XX> -> canonico = N<zone>00<XX-800>
            head = old[:-4]
            entity = int(old[-4:]) - NODE_OFFSET
            new = f"{head}{entity:04d}"
            if new in nodes:
                # Conflito — pula (nao deveria acontecer)
                print(f"  ! conflito ao reverter {old} -> {new} em {p.name}")
                continue
            bp = nodes.pop(old)
            bp["vnum"] = new
            nodes[new] = bp
            changed = True
            total += 1
        if changed:
            _atomic_write(p, data)
            print(f"  wrote {p.relative_to(data_root)} (nodes revertidos)")
    # 3. Atualizar zone.json: spawns NPC N<...> -> P<...>
    for p in sorted((data_root / "world").rglob("zone.json")):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as e:
            print(f"  ! erro lendo {p}: {e}", file=sys.stderr)
            continue
        changed = False
        for entry in (data.get("spawn") or []):
            if not isinstance(entry, dict):
                continue
            v = str(entry.get("vnum", ""))
            t = str(entry.get("type", ""))
            if t == "npc" and v.startswith("N"):
                entry["vnum"] = _n_to_p(v)
                changed = True
                total += 1
        if changed:
            _atomic_write(p, data)
            print(f"  wrote {p.relative_to(data_root)} (spawns NPC N->P)")
    return total


def remigrate_verify(data_root: Path) -> int:
    """Verifica que NPCs estao em P<...>, nodes em N<...> canonico, 0 colisoes."""
    p_vnums: set[str] = set()
    n_vnums: set[str] = set()
    errors: list[str] = []
    for p in (data_root / "world").rglob("npcs.json"):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as e:
            errors.append(f"{p}: {e}")
            continue
        for v, npc in (data.get("npcs") or {}).items():
            if not v.startswith("P"):
                errors.append(f"{p}: NPC {v} nao comeca com P")
            else:
                p_vnums.add(v)
            if isinstance(npc, dict) and npc.get("kind") != "npc":
                errors.append(f"{p}: {v} kind != npc")
    for p in (data_root / "world").rglob("nodes.json"):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as e:
            errors.append(f"{p}: {e}")
            continue
        for v, node in (data.get("nodes") or {}).items():
            if not v.startswith("N"):
                errors.append(f"{p}: node {v} nao comeca com N")
            else:
                n_vnums.add(v)
    # Sem colisao entre P-vnums e N-vnums (impossivel, prefixos diferentes)
    # Mas verifica que nenhum spawn NPC usa N<...>
    for p in (data_root / "world").rglob("zone.json"):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as e:
            errors.append(f"{p}: {e}")
            continue
        for entry in (data.get("spawn") or []):
            if not isinstance(entry, dict):
                continue
            v = str(entry.get("vnum", ""))
            t = str(entry.get("type", ""))
            if t == "npc" and not v.startswith("P"):
                errors.append(f"{p}: spawn NPC {v} sem prefixo P")
            if t == "node" and not v.startswith("N"):
                errors.append(f"{p}: spawn node {v} sem prefixo N")
    if errors:
        print("# ERROS:", file=sys.stderr)
        for e in errors:
            print(f"  - {e}", file=sys.stderr)
        return 1
    print(f"# verify OK: {len(p_vnums)} NPCs em P<...>, {len(n_vnums)} nodes em N<...>, 0 erros")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Re-migra NPC N<...> -> P<...> e reverte nodes")
    p.add_argument("--data-root", type=Path, default=DEFAULT_DATA_ROOT)
    g = p.add_mutually_exclusive_group()
    g.add_argument("--dry-run", action="store_true", default=True)
    g.add_argument("--apply", action="store_true")
    g.add_argument("--verify", action="store_true")
    args = p.parse_args(argv)
    if args.verify:
        return remigrate_verify(args.data_root)
    if args.apply:
        n = remigrate_apply(args.data_root)
        print(f"# total alteracoes: {n}")
        return 0
    remigrate_dry_run(args.data_root)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
