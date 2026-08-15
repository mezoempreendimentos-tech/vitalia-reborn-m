"""Humanize — renderiza listas de ingredients em texto bilíngue.

Funções:
    - humanize_ingredients: lista de (vnum, qty) → string formatada
        PT-BR/EN ("2 cobres e carvalho" / "2 coppers and oak")
"""
from __future__ import annotations


def humanize_ingredients(
    used: list[tuple[str, int]],
    lang: str = "pt",
    *,
    material_loader=None,
) -> str:
    """Renderiza lista de materials usados em PT-BR (ou EN).

    Args:
        used: lista de (vnum, qty)
        lang: "pt" ou "en"
        material_loader: pra pegar name/name_plural

    Returns: "2 cobres e carvalho" / "1 morango"
    """
    if material_loader is None:
        return ", ".join(f"{v}x{q}" for v, q in used)
    parts: list[str] = []
    for vnum, qty in used:
        bp = material_loader.get(vnum)
        if bp is None:
            parts.append(f"{v}x{qty}")
            continue
        name_dict = bp.get("name", {})
        plural_dict = bp.get("name_plural", {})
        singular = name_dict.get(lang, vnum)
        plural = plural_dict.get(lang, singular)
        if qty == 1:
            parts.append(singular)
        else:
            # Plural vem do blueprint (name_plural). v0.1 não tenta pluralizar
            # automaticamente — confiança no autor do data.
            part = f"{qty} {plural}"
            parts.append(part)
    if not parts:
        return ""
    if len(parts) == 1:
        return parts[0]
    if len(parts) == 2:
        sep = " e " if lang == "pt" else " and "
        return f"{parts[0]}{sep}{parts[1]}"
    # 3+: "A, B e C" / "A, B, and C"
    if lang == "pt":
        return ", ".join(parts[:-1]) + f" e {parts[-1]}"
    return ", ".join(parts[:-1]) + f", and {parts[-1]}"
