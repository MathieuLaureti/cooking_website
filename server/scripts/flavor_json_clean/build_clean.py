"""Build cleaned JSON array from source + manifest review state."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from manifest import Manifest


def include_index(source_index: int, manifest: Manifest) -> bool:
    flagged = manifest.flagged_index_set()
    if source_index not in flagged:
        return True
    decision = manifest.decision_for(source_index)
    return decision == "keep"


def build_cleaned_entries(source: list[Any], manifest: Manifest) -> list[Any]:
    if manifest.flagged_index_set():
        pending = [
            int(item["source_index"])
            for item in manifest.flagged_entries
            if manifest.decision_for(int(item["source_index"])) is None
        ]
        if pending:
            raise ValueError(
                f"Manual review incomplete: {len(pending)} flagged rows still need y/n "
                f"(first pending index {pending[0]})"
            )
    return [entry for i, entry in enumerate(source) if include_index(i, manifest)]


def write_cleaned_json(source: list[Any], manifest: Manifest) -> Path:
    cleaned = build_cleaned_entries(source, manifest)
    path = manifest.abs_cleaned()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(cleaned, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path