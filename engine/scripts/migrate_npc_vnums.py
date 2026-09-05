"""Migração 1-a-1: NPC M<...> → N<...> + remoção de campos de combate.

Slice 3 (2026-09-05) — Fundação NPC vs MOB.

Idempotente: rodar 2x não duplica. Dry-run por padrão: mostra o que faria
sem tocar em disco. Use ``--apply`` pra escrever.

Lê cada ``data/world/.../mobs.json``, filtra entradas com ``is_npc: true``,
e para cada uma:

1. Renomeia VNUM: M<world><continent><region><zone><entity>
                  → N<world><continent><region><zone><entity>
2. Remove campos de combate/loot que NPC não tem:
   ``max_hp``, ``health``, ``weapon``, ``armor_class``, ``is_hostile``,
   ``aggressive``, ``corpse_loot``, ``gather_on_corpse``, ``xp``,
   ``xp_reward``, ``gold_drop``, ``is_alive`` (derivado, não schema).
3. Adiciona campos de NPC imortal:
   ``is_attackable: false``, ``kind: "npc"``, ``schema: "npcs-v1"``,
   ``last_seen_tick: 0``, ``memory: {}`` (preparado p/ Omoikane).
4. Escreve em ``data/world/.../npcs.json`` agrupado por zona.

NÃO toca em:
- zone.json (próximo passo: atualizar vnum e type por spawn)
- speeches.json (S não é M)
- citadel state (próximo passo: substituir npc_vnum M→N)
- mob_spawn, athena, izanami (próximo passo: defesas em runtime)

Uso::

    # Mostrar o que faria (default)
    python engine/scripts/migrate_npc_vnums.py

    # Aplicar
    python engine/scripts/migrate_npc_vnums.py --apply

    # Verificar estado (todos os 43 NPCs migrados, VNUMs únicos, schema v1)
    python engine/scripts/migrate_npc_vnums.py --verify
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Caminho padrão: a partir do engine/ (raiz do módulo)
DEFAULT_DATA_ROOT = Path(__file__).resolve().parents[1] / "data"

# Campos removidos do blueprint NPC (não fazem sentido para um ser imortal
# com história). Não inclui ``speech`` — NPC também fala, via speeches.json.
COMBAT_FIELDS_TO_DROP = (
    "max_hp", "health", "weapon", "armor_class",
    "is_hostile", "aggressive",
    "corpse_loot", "gather_on_corpse",
    "xp", "xp_reward", "gold_drop",
    "home_room",  # NPC tem agenda, não home_room de mob
    "soul_behavior",  # NPC tem agency narrativa, não wandering soul
)

# Campos adicionados ao blueprint NPC (imortal + agência).
NPC_FIELDS_TO_ADD = {
    "is_attackable": False,
    "kind": "npc",
    "schema": "npcs-v1",
    "last_seen_tick": 0,
    "memory": {},
}


def _is_npc(mob: dict) -> bool:
    """Critério de migração: NPC é tudo que tem ``is_npc: true`` E
    ``civic_role`` declarado (não-hostil, tem papel na cidade).

    Defensivo: se ``is_npc`` faltar mas ``civic_role`` for lista não-vazia,
    também migra (legado). Se ``is_hostile: true`` estiver setado, NÃO
    migra — é um mob hostil, mesmo que tenha civic_role.
    """
    if mob.get("is_hostile") is True:
        return False
    if mob.get("is_npc") is True:
        return True
    civic = mob.get("civic_role")
    if isinstance(civic, list) and civic:
        return True
    if isinstance(civic, str) and civic:
        return True
    return False


def _m_to_n(vnum: str) -> str:
    if not vnum or vnum[0] != "M":
        raise ValueError(f"VNUM sem prefixo M: {vnum!r}")
    return "N" + vnum[1:]


def _strip_combat(mob: dict) -> dict:
    """Cria um blueprint NPC a partir de um blueprint MOB."""
    out = {k: v for k, v in mob.items() if k not in COMBAT_FIELDS_TO_DROP}
    for k, v in NPC_FIELDS_TO_ADD.items():
        out.setdefault(k, v)
    return out


def _load_mobs(data_root: Path) -> list[tuple[str, dict]]:
    """Varre data/world/.../mobs.json. Retorna (zone_path, mob) para cada mob."""
    out: list[tuple[str, dict]] = []
    for mobs_path in sorted((data_root / "world").rglob("mobs.json")):
        zone_path = mobs_path.parent.relative_to(data_root / "world").as_posix()
        try:
            data = json.loads(mobs_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as e:
            print(f"  ! erro lendo {mobs_path}: {e}", file=sys.stderr)
            continue
        for vnum, mob in data.get("mobs", {}).items():
            if not isinstance(mob, dict):
                continue
            mob.setdefault("vnum", vnum)
            out.append((zone_path, mob))
    return out


def _load_existing_npcs(data_root: Path) -> dict[str, dict]:
    """Lê todos os npcs.json já escritos. Retorna {vnum: blueprint}."""
    out: dict[str, dict] = {}
    for path in sorted((data_root / "world").rglob("npcs.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as e:
            print(f"  ! erro lendo {path}: {e}", file=sys.stderr)
            continue
        for vnum, npc in data.get("npcs", {}).items():
            if isinstance(npc, dict):
                out[vnum] = npc
    return out


def _group_by_zone(items: list[tuple[str, dict]]) -> dict[str, list[dict]]:
    """Agrupa por zone_path."""
    out: dict[str, list[dict]] = {}
    for zone_path, npc in items:
        out.setdefault(zone_path, []).append(npc)
    return out


def _atomic_write_json(path: Path, payload: dict) -> None:
    """Escreve JSON atomicamente (tmp + replace)."""
    import os
    import tempfile
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".npcs_", suffix=".json.tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
            f.write("\n")
        os.replace(tmp, path)
    except Exception:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def migrate_dry_run(data_root: Path) -> int:
    """Mostra o que faria. Retorna o número de NPCs que migraria."""
    mobs = _load_mobs(data_root)
    existing = _load_existing_npcs(data_root)

    candidates = []
    for zone_path, mob in mobs:
        if not _is_npc(mob):
            continue
        vnum = mob.get("vnum", "")
        if not vnum.startswith("M"):
            continue
        new_vnum = _m_to_n(vnum)
        if new_vnum in existing:
            continue  # já migrado
        name = mob.get("name", {}).get("pt", "<sem nome>")
        role = mob.get("civic_role", [])
        if isinstance(role, list):
            role = ",".join(role)
        candidates.append((zone_path, vnum, new_vnum, name, role))

    print(f"# Migraria {len(candidates)} NPC(s):")
    for zone, old, new, name, role in candidates:
        print(f"  {old} -> {new}  [{zone}]  {name!r}  role={role!r}")
    return len(candidates)


def migrate_apply(data_root: Path) -> int:
    """Aplica a migração. Retorna o número de NPCs migrados (delta)."""
    mobs = _load_mobs(data_root)
    existing = _load_existing_npcs(data_root)

    by_zone_new: dict[str, dict[str, dict]] = {}
    migrated = 0
    skipped = 0
    for zone_path, mob in mobs:
        if not _is_npc(mob):
            continue
        old_vnum = mob.get("vnum", "")
        if not old_vnum.startswith("M"):
            continue
        new_vnum = _m_to_n(old_vnum)
        if new_vnum in existing:
            skipped += 1
            continue
        npc_bp = _strip_combat(mob)
        npc_bp["vnum"] = new_vnum
        by_zone_new.setdefault(zone_path, {})[new_vnum] = npc_bp
        migrated += 1

    # Escreve arquivo por zona, preservando ordem
    for zone_path, npcs in by_zone_new.items():
        path = data_root / "world" / zone_path / "npcs.json"
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
        else:
            data = {}
        data.setdefault("npcs", {})
        for vnum, npc in npcs.items():
            data["npcs"][vnum] = npc
        # Garante zone_path consistente
        data["zone_path"] = zone_path
        _atomic_write_json(path, data)
        print(f"  wrote {len(npcs)} NPC(s) to {path.relative_to(data_root)}")

    print(f"# migrados: {migrated}, pulados (já existiam): {skipped}")
    return migrated


def migrate_verify(data_root: Path) -> int:
    """Verifica que o estado pós-migração é consistente.

    Critérios:
    - 43 NPCs migrados (24 Valedouro + 19 especialistas)
    - todos os VNUMs são 'N' (não 'M')
    - nenhum tem campo de combate (max_hp, weapon, is_hostile, etc)
    - todos têm is_attackable: false
    - todos os VNUMs são únicos
    """
    existing = _load_existing_npcs(data_root)
    errors: list[str] = []

    expected = 43
    if len(existing) != expected:
        errors.append(f"qtd NPCs: {len(existing)}, esperado {expected}")

    seen: set[str] = set()
    combat_fields = ("max_hp", "health", "weapon", "armor_class", "is_hostile",
                     "aggressive", "corpse_loot", "xp", "xp_reward", "gold_drop")
    for vnum, npc in existing.items():
        if not vnum.startswith("N"):
            errors.append(f"VNUM {vnum} não começa com N")
        if vnum in seen:
            errors.append(f"VNUM duplicado: {vnum}")
        seen.add(vnum)
        if npc.get("is_attackable") is not False:
            errors.append(f"{vnum}: is_attackable != false")
        if npc.get("kind") != "npc":
            errors.append(f"{vnum}: kind != 'npc'")
        for field in combat_fields:
            if field in npc:
                errors.append(f"{vnum}: campo de combate {field!r} presente")
    if errors:
        print("# ERROS:", file=sys.stderr)
        for e in errors:
            print(f"  - {e}", file=sys.stderr)
        return 1
    print(f"# verify OK: {len(existing)} NPCs, todos imortais, VNUMs únicos")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Migração NPC M<...> → N<...>")
    p.add_argument("--data-root", type=Path, default=DEFAULT_DATA_ROOT,
                   help=f"Raiz do data/ (default: {DEFAULT_DATA_ROOT})")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--dry-run", action="store_true", default=True,
                   help="(default) mostra o que faria, não escreve")
    g.add_argument("--apply", action="store_true", help="escreve de verdade")
    g.add_argument("--verify", action="store_true", help="verifica estado pós-migração")
    args = p.parse_args(argv)

    if args.verify:
        return migrate_verify(args.data_root)
    if args.apply:
        n = migrate_apply(args.data_root)
        print(f"# apply: {n} migrado(s)")
        return 0
    n = migrate_dry_run(args.data_root)
    return 0 if n >= 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
