#!/usr/bin/env python3
"""Interactive y/n review for rule-flagged JSON rows; write cleaned output.

    docker compose exec -it server python scripts/flavor_json_clean/review.py \\
      --manifest scripts/flavor_json_clean/runs/vegetarian/manifest.json

    docker compose exec server python scripts/flavor_json_clean/review.py \\
      --manifest ... --build-only
"""

from __future__ import annotations

import argparse
import json
import sys
import termios
import tty
from pathlib import Path

TOOL_DIR = Path(__file__).resolve().parent
SERVER_ROOT = TOOL_DIR.parent.parent
if str(SERVER_ROOT) not in sys.path:
    sys.path.insert(0, str(SERVER_ROOT))
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

from build_clean import write_cleaned_json  # noqa: E402
from manifest import load_manifest, save_manifest, utc_now_iso  # noqa: E402


def _snippet(entry: dict) -> str:
    title = entry.get("title", "?")
    ingredients = entry.get("Ingredient") or []
    preview = ingredients[:5]
    lines = [f"title: {title}", f"pairings_sample: {preview}"]
    for key in ("Flavor", "Volume", "Tip"):
        if entry.get(key):
            lines.append(f"{key}: {str(entry[key])[:120]}")
    return "\n".join(lines)


def _decision_from_text(line: str) -> str | None:
    text = line.strip().lower()
    if text in ("y", "yes", ""):
        return "keep"
    if text in ("n", "no"):
        return "drop"
    if text in ("q", "quit"):
        return "q"
    return None


def _prompt_yes_no() -> str | None:
    prompt = "Keep this row? [y]es / [n]o / [q]uit (single key, no Enter): "
    if not sys.stdin.isatty():
        while True:
            try:
                choice = _decision_from_text(input(prompt))
            except EOFError:
                return "q"
            if choice is not None:
                return choice
            print("Enter y, n, or q.")

    sys.stdout.write(prompt)
    sys.stdout.flush()
    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    try:
        tty.setcbreak(fd)
        while True:
            try:
                ch = sys.stdin.read(1).lower()
            except EOFError:
                return "q"
            if ch in ("y",):
                sys.stdout.write("y\n")
                sys.stdout.flush()
                return "keep"
            if ch in ("n",):
                sys.stdout.write("n\n")
                sys.stdout.flush()
                return "drop"
            if ch in ("q",):
                sys.stdout.write("q\n")
                sys.stdout.flush()
                return "q"
            if ch in ("\n", "\r"):
                sys.stdout.write("\n")
                sys.stdout.flush()
                return "keep"
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)


def run_review(manifest_path: Path, *, build_only: bool) -> int:
    manifest = load_manifest(manifest_path)
    source = json.loads(manifest.abs_source().read_text(encoding="utf-8"))

    if not build_only:
        for item in manifest.flagged_entries:
            index = int(item["source_index"])
            if manifest.decision_for(index) is not None:
                continue
            reason = item.get("reason", "?")
            print("\n" + "=" * 72)
            print(f"source_index={index} · reason={reason}")
            print(_snippet(item.get("entry") or {}))
            decision = _prompt_yes_no()
            if decision == "q":
                save_manifest(manifest, manifest_path)
                print("Saved progress. Re-run review.py to continue.", file=sys.stderr)
                return 0
            manifest.review_decisions[str(index)] = decision
            save_manifest(manifest, manifest_path)

    path = write_cleaned_json(source, manifest)
    manifest.review_completed_at = utc_now_iso()
    save_manifest(manifest, manifest_path)
    kept = len(json.loads(path.read_text(encoding="utf-8")))
    print(f"Wrote {kept} entries to {path}", file=sys.stderr)
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Manual review of flagged JSON rows.")
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument(
        "--build-only",
        action="store_true",
        help="Skip prompts; build cleaned JSON if all flagged rows have decisions",
    )
    args = parser.parse_args()
    raise SystemExit(run_review(args.manifest, build_only=args.build_only))


if __name__ == "__main__":
    main()