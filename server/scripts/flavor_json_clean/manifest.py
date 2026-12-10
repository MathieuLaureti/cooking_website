"""Manifest state for rules scan + manual review runs."""

from __future__ import annotations

import json
from copy import deepcopy
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


MANIFEST_VERSION = 2


def server_root() -> Path:
    return Path(__file__).resolve().parent.parent.parent


def resolve_path(relative: str) -> Path:
    path = Path(relative)
    if path.is_absolute():
        return path
    return server_root() / path


@dataclass
class Manifest:
    profile_id: str
    source_path: str
    flagged_path: str
    cleaned_path: str
    version: int = MANIFEST_VERSION
    scan_completed_at: str | None = None
    scan_total: int = 0
    scan_auto_kept: int = 0
    scan_candidates: int = 0
    flagged_entries: list[dict[str, Any]] = field(default_factory=list)
    review_decisions: dict[str, str] = field(default_factory=dict)
    review_completed_at: str | None = None

    def abs_source(self) -> Path:
        return resolve_path(self.source_path)

    def abs_flagged(self) -> Path:
        return resolve_path(self.flagged_path)

    def abs_cleaned(self) -> Path:
        return resolve_path(self.cleaned_path)

    def flagged_index_set(self) -> set[int]:
        return {int(item["source_index"]) for item in self.flagged_entries}

    def decision_for(self, source_index: int) -> str | None:
        return self.review_decisions.get(str(source_index))

    def reset_scan(self) -> None:
        self.scan_completed_at = None
        self.scan_total = 0
        self.scan_auto_kept = 0
        self.scan_candidates = 0
        self.flagged_entries = []
        self.review_decisions = {}
        self.review_completed_at = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": self.version,
            "profile_id": self.profile_id,
            "source_path": self.source_path,
            "flagged_path": self.flagged_path,
            "cleaned_path": self.cleaned_path,
            "scan": {
                "completed_at": self.scan_completed_at,
                "total": self.scan_total,
                "auto_kept": self.scan_auto_kept,
                "candidates": self.scan_candidates,
            },
            "flagged_entries": self.flagged_entries,
            "review": {
                "decisions": self.review_decisions,
                "completed_at": self.review_completed_at,
            },
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Manifest:
        version = int(data.get("version", MANIFEST_VERSION))
        if version < MANIFEST_VERSION:
            raise ValueError(
                f"Manifest version {version} is outdated; re-init from profile "
                f"(delete runs/*/manifest.json and use scan.py --init-profile)"
            )
        scan = data.get("scan") or {}
        review = data.get("review") or {}
        return cls(
            profile_id=str(data["profile_id"]),
            source_path=str(data["source_path"]),
            flagged_path=str(data["flagged_path"]),
            cleaned_path=str(data["cleaned_path"]),
            version=version,
            scan_completed_at=scan.get("completed_at"),
            scan_total=int(scan.get("total", 0)),
            scan_auto_kept=int(scan.get("auto_kept", 0)),
            scan_candidates=int(scan.get("candidates", 0)),
            flagged_entries=list(data.get("flagged_entries") or []),
            review_decisions={str(k): str(v) for k, v in (review.get("decisions") or {}).items()},
            review_completed_at=review.get("completed_at"),
        )


def load_manifest(path: Path) -> Manifest:
    data = json.loads(path.read_text(encoding="utf-8"))
    return Manifest.from_dict(data)


def save_manifest(manifest: Manifest, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(manifest.to_dict(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def init_manifest_from_profile(profile_path: Path) -> Manifest:
    profile = json.loads(profile_path.read_text(encoding="utf-8"))
    paths = profile["default_paths"]
    return Manifest(
        profile_id=profile["profile_id"],
        source_path=paths["source"],
        flagged_path=paths["flagged"],
        cleaned_path=paths["cleaned"],
    )


def load_profile(profile_path: Path) -> dict[str, Any]:
    return json.loads(profile_path.read_text(encoding="utf-8"))


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def write_flagged_snapshot(manifest: Manifest) -> None:
    path = manifest.abs_flagged()
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = deepcopy(manifest.flagged_entries)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")