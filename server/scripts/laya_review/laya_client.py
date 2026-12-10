"""Laya classify helper for JSON review toolkit."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.ingredient_match import CLOSE_GAP, NONE, decide

VALID = "valid"
CHOICES = (VALID, "cross_ref", "narrative", "product_note", "unclear")
DEFAULT_AUTO_ACCEPT = 0.55
DEFAULT_CLOSE_GAP = CLOSE_GAP


@dataclass(frozen=True)
class ClassifyOutcome:
    flagged: bool
    choice: str | None
    confidence: float | None
    probabilities: dict[str, float] | None
    error: str | None = None


def load_instructions(profile: dict[str, Any], profile_path: Path) -> str:
    few_shot_rel = profile["few_shot_path"]
    few_shot_path = Path(few_shot_rel)
    if not few_shot_path.is_absolute():
        root = Path(__file__).resolve().parent.parent.parent
        few_shot_path = root / few_shot_rel
    payload = json.loads(few_shot_path.read_text(encoding="utf-8"))
    parts = [payload.get("instructions_preamble", "")]
    for example in payload.get("examples", []):
        parts.append(f"Example ({example.get('label')}): {example.get('note', '')}")
        parts.append(json.dumps(example.get("entry", {}), ensure_ascii=False)[:2000])
    return "\n".join(parts)


def laya_criteria() -> dict[str, str]:
    return {
        VALID: "Valid — standalone ingredient headword with proper pairing list",
        "cross_ref": "Cross-reference — title points to another entry, not standalone",
        "narrative": "Narrative — recipe quotes or prose in pairings, not ingredient names",
        "product_note": "Product — brand or single product note, not a generic ingredient",
        "unclear": "Unclear — cannot classify confidently",
        NONE: "None of these fit",
    }


def entry_state_text(entry: dict[str, Any], max_len: int = 3800) -> str:
    text = json.dumps(entry, ensure_ascii=False)
    if len(text) <= max_len:
        return text
    return text[: max_len - 3] + "..."


def choice_strength(
    choice: str | None,
    confidence: float | None,
    probabilities: dict[str, float],
) -> float | None:
    if choice and choice in probabilities:
        return probabilities[choice]
    return confidence


def uncertain(
    choice: str | None,
    confidence: float | None,
    probabilities: dict[str, float],
    *,
    auto_accept: float = DEFAULT_AUTO_ACCEPT,
    close_gap: float = DEFAULT_CLOSE_GAP,
) -> bool:
    strength = choice_strength(choice, confidence, probabilities)
    if strength is None or strength < auto_accept:
        return True
    probs = probabilities or {}
    ranked = sorted(probs.values(), reverse=True)
    if len(ranked) >= 2 and ranked[0] - ranked[1] < close_gap:
        return True
    return False


def classify_entry(
    entry: dict[str, Any],
    instructions: str,
    *,
    valid_choice: str = VALID,
    auto_accept: float = DEFAULT_AUTO_ACCEPT,
    close_gap: float = DEFAULT_CLOSE_GAP,
    state_max_len: int = 3800,
) -> ClassifyOutcome:
    try:
        choice, confidence, probabilities = decide(
            entry_state_text(entry, max_len=state_max_len),
            instructions,
            laya_criteria(),
            focus=False,
            reject_ambiguous=False,
        )
    except Exception as exc:
        return ClassifyOutcome(
            flagged=True,
            choice=None,
            confidence=None,
            probabilities=None,
            error=str(exc)[:2000],
        )

    if choice is None or choice not in CHOICES:
        choice = "unclear"

    probs = probabilities or {}
    flagged = choice != valid_choice or uncertain(
        choice,
        confidence,
        probs,
        auto_accept=auto_accept,
        close_gap=close_gap,
    )
    return ClassifyOutcome(
        flagged=flagged,
        choice=choice,
        confidence=confidence,
        probabilities=probs or None,
        error=None,
    )