"""Unit tests for scripts/flavor_json_clean."""

import json
import sys
from pathlib import Path

import pytest

TOOL_DIR = Path(__file__).resolve().parent.parent / "scripts" / "flavor_json_clean"
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

from build_clean import build_cleaned_entries, include_index  # noqa: E402
from manifest import Manifest, init_manifest_from_profile, load_manifest, save_manifest  # noqa: E402
from rules import (  # noqa: E402
    REASON_BLANK_PAIRS_ONLY,
    REASON_EMPTY_INGREDIENT,
    REASON_NO_INGREDIENT,
    has_real_pairing_list,
    junk_reason,
)

GOOD_ENTRY = {
    "title": "AÇAI",
    "Ingredient": [["bananas", 2], ["berries", 1]],
}

TITLE_ONLY = {"title": "ALMONDS (and UNSWEETENED ALMOND BUTTER;"}

BLANK_ONLY = {
    "title": "ANNATTO (see ACHIOTE)",
    "Ingredient": [[" ", 1]],
}

EMPTY_LIST = {
    "title": "TEST",
    "Ingredient": [],
}


def test_has_real_pairing_list_good_row():
    assert has_real_pairing_list(GOOD_ENTRY) is True
    assert junk_reason(GOOD_ENTRY) is None


def test_junk_reason_no_ingredient():
    assert junk_reason(TITLE_ONLY) == REASON_NO_INGREDIENT


def test_junk_reason_empty_ingredient():
    assert junk_reason(EMPTY_LIST) == REASON_EMPTY_INGREDIENT


def test_junk_reason_blank_pairs_only():
    assert junk_reason(BLANK_ONLY) == REASON_BLANK_PAIRS_ONLY


def test_include_index_non_flagged_auto_kept():
    manifest = Manifest(
        profile_id="t",
        source_path="a.json",
        flagged_path="f.json",
        cleaned_path="c.json",
        flagged_entries=[{"source_index": 1, "entry": {}, "reason": "no_ingredient"}],
    )
    assert include_index(0, manifest) is True
    assert include_index(1, manifest) is False
    manifest.review_decisions["1"] = "keep"
    assert include_index(1, manifest) is True
    manifest.review_decisions["1"] = "drop"
    assert include_index(1, manifest) is False


def test_build_cleaned_requires_all_flagged_reviewed():
    source = [{"title": "a"}, {"title": "b"}, {"title": "c"}]
    manifest = Manifest(
        profile_id="t",
        source_path="a.json",
        flagged_path="f.json",
        cleaned_path="c.json",
        flagged_entries=[{"source_index": 1, "entry": source[1], "reason": "no_ingredient"}],
    )
    with pytest.raises(ValueError, match="incomplete"):
        build_cleaned_entries(source, manifest)
    manifest.review_decisions["1"] = "drop"
    out = build_cleaned_entries(source, manifest)
    assert [e["title"] for e in out] == ["a", "c"]


def test_manifest_roundtrip(tmp_path: Path):
    manifest = init_manifest_from_profile(TOOL_DIR / "profiles" / "vegetarian_bible.json")
    path = tmp_path / "manifest.json"
    save_manifest(manifest, path)
    loaded = load_manifest(path)
    assert loaded.profile_id == "vegetarian_bible"
    assert loaded.version == 2
    assert loaded.source_path.endswith("data_vegetarian_bible.json")