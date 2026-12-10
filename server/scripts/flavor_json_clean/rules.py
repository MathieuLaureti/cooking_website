"""Pairing-list rules for vegetarian Flavor Bible JSON rows."""

from __future__ import annotations

from typing import Any

REASON_NO_INGREDIENT = "no_ingredient"
REASON_EMPTY_INGREDIENT = "empty_ingredient"
REASON_BLANK_PAIRS_ONLY = "blank_pairs_only"


def pairing_names(entry: dict[str, Any]) -> list[str]:
    raw = entry.get("Ingredient")
    if not isinstance(raw, list):
        return []
    names: list[str] = []
    for pair in raw:
        if not isinstance(pair, list) or len(pair) < 1:
            continue
        names.append(str(pair[0]).strip())
    return names


def has_real_pairing_list(entry: dict[str, Any]) -> bool:
    return any(name for name in pairing_names(entry))


def junk_reason(entry: dict[str, Any]) -> str | None:
    if has_real_pairing_list(entry):
        return None
    if "Ingredient" not in entry:
        return REASON_NO_INGREDIENT
    raw = entry.get("Ingredient")
    if isinstance(raw, list) and len(raw) == 0:
        return REASON_EMPTY_INGREDIENT
    return REASON_BLANK_PAIRS_ONLY