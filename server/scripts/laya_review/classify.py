#!/usr/bin/env python3
"""Laya classify every row in a source JSON array; update manifest with flagged rows.

    docker compose exec server python scripts/laya_review/classify.py \\
      --manifest scripts/laya_review/runs/vegetarian/manifest.json

    docker compose exec server python scripts/laya_review/classify.py \\
      --init-profile scripts/laya_review/profiles/vegetarian_bible.json \\
      --manifest scripts/laya_review/runs/vegetarian/manifest.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REVIEW_DIR = Path(__file__).resolve().parent
SERVER_ROOT = REVIEW_DIR.parent.parent
if str(SERVER_ROOT) not in sys.path:
    sys.path.insert(0, str(SERVER_ROOT))
if str(REVIEW_DIR) not in sys.path:
    sys.path.insert(0, str(REVIEW_DIR))

from laya_client import ClassifyOutcome, classify_entry, load_instructions  # noqa: E402
from manifest import (  # noqa: E402
    load_manifest,
    load_profile,
    save_manifest,
    init_manifest_from_profile,
    utc_now_iso,
    write_flagged_snapshot,
)


def _load_source(manifest) -> list:
    data = json.loads(manifest.abs_source().read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError("Source JSON must be an array")
    return data


def run_classify(manifest_path: Path, profile_path: Path, *, flush_every: int = 1) -> int:
    profile = load_profile(profile_path)
    if manifest_path.exists():
        manifest = load_manifest(manifest_path)
    else:
        manifest = init_manifest_from_profile(profile_path)
        manifest_path.parent.mkdir(parents=True, exist_ok=True)

    source = _load_source(manifest)
    manifest.classify_total = len(source)
    instructions = load_instructions(profile, profile_path)
    valid_choice = profile.get("valid_choice", "valid")
    auto_accept = float(profile.get("auto_accept", 0.55))
    close_gap = float(profile.get("close_gap", 0.08))
    state_max_len = int(profile.get("state_max_len", 3800))

    start = manifest.classify_next_index
    for index in range(start, len(source)):
        entry = source[index]
        if not isinstance(entry, dict):
            manifest.classify_next_index = index + 1
            continue

        outcome: ClassifyOutcome = classify_entry(
            entry,
            instructions,
            valid_choice=valid_choice,
            auto_accept=auto_accept,
            close_gap=close_gap,
            state_max_len=state_max_len,
        )
        if outcome.flagged:
            manifest.flagged_entries.append(
                {
                    "source_index": index,
                    "entry": entry,
                    "laya": {
                        "choice": outcome.choice,
                        "confidence": outcome.confidence,
                        "probabilities": outcome.probabilities,
                        "error": outcome.error,
                    },
                }
            )
            manifest.classify_flagged += 1
        else:
            manifest.classify_auto_valid += 1

        manifest.classify_next_index = index + 1
        if (index + 1) % flush_every == 0 or index + 1 == len(source):
            save_manifest(manifest, manifest_path)
            write_flagged_snapshot(manifest)
            print(
                f"\r{classify_progress(index + 1, len(source), manifest)}",
                end="",
                file=sys.stderr,
                flush=True,
            )

    manifest.classify_completed_at = utc_now_iso()
    save_manifest(manifest, manifest_path)
    write_flagged_snapshot(manifest)
    print(file=sys.stderr)
    print(
        f"# classify done: total={manifest.classify_total} "
        f"auto_valid={manifest.classify_auto_valid} flagged={manifest.classify_flagged}",
        file=sys.stderr,
    )
    return 0


def classify_progress(done: int, total: int, manifest) -> str:
    return f"Laya {done}/{total} · auto_valid={manifest.classify_auto_valid} · flagged={manifest.classify_flagged}"


def main() -> None:
    parser = argparse.ArgumentParser(description="Classify JSON rows with Laya.")
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument(
        "--profile",
        type=Path,
        default=REVIEW_DIR / "profiles" / "vegetarian_bible.json",
    )
    parser.add_argument(
        "--init-profile",
        action="store_true",
        help="Create/overwrite manifest paths from profile defaults before classify",
    )
    parser.add_argument(
        "--reset-classify",
        action="store_true",
        help="Clear classify progress and flagged rows, then run from row 0",
    )
    args = parser.parse_args()

    if args.init_profile or not args.manifest.exists():
        manifest = init_manifest_from_profile(args.profile)
        args.manifest.parent.mkdir(parents=True, exist_ok=True)
        save_manifest(manifest, args.manifest)
    elif args.reset_classify:
        manifest = load_manifest(args.manifest)
        manifest.reset_classify()
        save_manifest(manifest, args.manifest)
        write_flagged_snapshot(manifest)

    raise SystemExit(run_classify(args.manifest, args.profile))


if __name__ == "__main__":
    main()