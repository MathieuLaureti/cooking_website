"""Unit tests for scripts/laya_review (no live Laya calls)."""

import json
import sys
from pathlib import Path

import pytest

LAYA_REVIEW = Path(__file__).resolve().parent.parent / "scripts" / "laya_review"
if str(LAYA_REVIEW) not in sys.path:
    sys.path.insert(0, str(LAYA_REVIEW))

from build_clean import build_cleaned_entries, include_index  # noqa: E402
from manifest import Manifest, init_manifest_from_profile  # noqa: E402
from laya_client import uncertain  # noqa: E402


def test_include_index_non_flagged_auto_kept():
    manifest = Manifest(
        profile_id="t",
        source_path="a.json",
        flagged_path="f.json",
        cleaned_path="c.json",
        flagged_entries=[{"source_index": 1, "entry": {}, "laya": {}}],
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
        flagged_entries=[{"source_index": 1, "entry": source[1], "laya": {}}],
    )
    with pytest.raises(ValueError, match="incomplete"):
        build_cleaned_entries(source, manifest)
    manifest.review_decisions["1"] = "drop"
    out = build_cleaned_entries(source, manifest)
    assert [e["title"] for e in out] == ["a", "c"]


def test_manifest_roundtrip(tmp_path: Path):
    manifest = init_manifest_from_profile(
        LAYA_REVIEW / "profiles" / "vegetarian_bible.json"
    )
    path = tmp_path / "manifest.json"
    from manifest import save_manifest, load_manifest

    save_manifest(manifest, path)
    loaded = load_manifest(path)
    assert loaded.profile_id == "vegetarian_bible"
    assert loaded.source_path.endswith("data_vegetarian_bible.json")


def test_uncertain_low_confidence():
    assert uncertain(0.5, {"valid": 0.5, "unclear": 0.3}) is True
    assert uncertain(0.9, {"valid": 0.9, "unclear": 0.88}) is True
    assert uncertain(0.9, {"valid": 0.9, "unclear": 0.2}) is False