#!/usr/bin/env python3
"""Rules scan: flag JSON rows without a real Ingredient pairing list.

    docker compose exec server python scripts/flavor_json_clean/scan.py \\
      --manifest scripts/flavor_json_clean/runs/vegetarian/manifest.json

    docker compose exec server python scripts/flavor_json_clean/scan.py \\
      --init-profile scripts/flavor_json_clean/profiles/vegetarian_bible.json \\
      --manifest scripts/flavor_json_clean/runs/vegetarian/manifest.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

TOOL_DIR = Path(__file__).resolve().parent
SERVER_ROOT = TOOL_DIR.parent.parent
if str(SERVER_ROOT) not in sys.path:
    sys.path.insert(0, str(SERVER_ROOT))
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

from manifest import (  # noqa: E402
    init_manifest_from_profile,
    load_manifest,
    load_profile,
    save_manifest,
    utc_now_iso,
    write_flagged_snapshot,
)
from rules import junk_reason  # noqa: E402


def _load_source(manifest) -> list:
    data = json.loads(manifest.abs_source().read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError("Source JSON must be an array")
    return data


def run_scan(manifest_path: Path, profile_path: Path) -> int:
    load_profile(profile_path)
    if manifest_path.exists():
        manifest = load_manifest(manifest_path)
    else:
        manifest = init_manifest_from_profile(profile_path)
        manifest_path.parent.mkdir(parents=True, exist_ok=True)

    source = _load_source(manifest)
    manifest.scan_total = len(source)
    manifest.flagged_entries = []
    manifest.scan_auto_kept = 0
    manifest.scan_candidates = 0

    for index, entry in enumerate(source):
        if not isinstance(entry, dict):
            manifest.scan_auto_kept += 1
            continue
        reason = junk_reason(entry)
        if reason is None:
            manifest.scan_auto_kept += 1
            continue
        manifest.flagged_entries.append(
            {
                "source_index": index,
                "entry": entry,
                "reason": reason,
            }
        )
        manifest.scan_candidates += 1

    manifest.scan_completed_at = utc_now_iso()
    save_manifest(manifest, manifest_path)
    write_flagged_snapshot(manifest)
    print(
        f"# scan done: total={manifest.scan_total} "
        f"auto_kept={manifest.scan_auto_kept} candidates={manifest.scan_candidates}",
        file=sys.stderr,
    )
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Scan JSON rows for missing pairing lists.")
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument(
        "--profile",
        type=Path,
        default=TOOL_DIR / "profiles" / "vegetarian_bible.json",
    )
    parser.add_argument(
        "--init-profile",
        action="store_true",
        help="Create/overwrite manifest paths from profile defaults before scan",
    )
    parser.add_argument(
        "--rescan",
        action="store_true",
        help="Clear scan results and review decisions, then scan again",
    )
    args = parser.parse_args()

    if args.init_profile or not args.manifest.exists():
        manifest = init_manifest_from_profile(args.profile)
        args.manifest.parent.mkdir(parents=True, exist_ok=True)
        save_manifest(manifest, args.manifest)
    elif args.rescan:
        manifest = load_manifest(args.manifest)
        manifest.reset_scan()
        save_manifest(manifest, args.manifest)
        write_flagged_snapshot(manifest)

    raise SystemExit(run_scan(args.manifest, args.profile))


if __name__ == "__main__":
    main()