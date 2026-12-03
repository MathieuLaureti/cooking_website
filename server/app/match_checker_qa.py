"""Classify vegetarian match_checker rows for admin review (rules + optional Laya)."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Awaitable

from app.ingredient_match import AUTO_ACCEPT, CLOSE_GAP, NONE, decide

FEW_SHOT_PATH = (
    Path(__file__).resolve().parent.parent / "scripts" / "flavor" / "qa_few_shot.json"
)

VALID = "valid"
CROSS_REF = "cross_ref"
NARRATIVE = "narrative"
PRODUCT_NOTE = "product_note"
UNCLEAR = "unclear"
RULE_ONLY = "rule_only"

LAYA_ACTIONS = (VALID, CROSS_REF, NARRATIVE, PRODUCT_NOTE, UNCLEAR)


@dataclass(frozen=True)
class PairingRow:
    id: int
    title: str
    avoid: list[str]
    affinities: list[str]
    matches: list[tuple[str, int]]
    attributes: dict[str, str]
    vegetarian: bool

    def to_entry_dict(self) -> dict[str, Any]:
        entry: dict[str, Any] = {"title": self.title}
        for key, value in sorted(self.attributes.items()):
            if value:
                entry[key] = value
        if self.affinities:
            entry["Afinities"] = self.affinities
        if self.avoid:
            entry["Avoid"] = self.avoid
        entry["Ingredient"] = [[name, score] for name, score in self.matches]
        return entry


@dataclass(frozen=True)
class QaFinding:
    row: PairingRow
    suggested_action: str
    source_layer: str
    confidence: float | None
    probabilities: dict[str, float] | None
    rule_reasons: list[str]

    def snippet(self) -> dict[str, Any]:
        preview_matches = [
            [name, score] for name, score in self.row.matches[:8]
        ]
        return {
            "attributes": dict(list(self.row.attributes.items())[:12]),
            "matches_preview": preview_matches,
            "matches_total": len(self.row.matches),
            "affinities_preview": self.row.affinities[:5],
            "rule_reasons": self.rule_reasons,
        }


ProgressCallback = Callable[[str, int, int, int], Awaitable[None] | None]

_CROSS_REF_RE = re.compile(r"\(\s*see\b", re.IGNORECASE)
_SENTENCE_RE = re.compile(r"[.!?].{10,}")


def _load_few_shot_instructions() -> str:
    if not FEW_SHOT_PATH.exists():
        return "Classify whether this JSON is a valid vegetarian Flavor Bible ingredient entry."
    payload = json.loads(FEW_SHOT_PATH.read_text(encoding="utf-8"))
    parts = [payload.get("instructions_preamble", "")]
    for example in payload.get("examples", []):
        parts.append(f"Example ({example.get('label')}): {example.get('note', '')}")
        parts.append(json.dumps(example.get("entry", {}), ensure_ascii=False)[:2000])
    return "\n".join(parts)


def _laya_criteria() -> dict[str, str]:
    return {
        VALID: "Valid — standalone ingredient headword with proper pairing list",
        CROSS_REF: "Cross-reference — title points to another entry, not standalone",
        NARRATIVE: "Narrative — recipe quotes or prose in pairings, not ingredient names",
        PRODUCT_NOTE: "Product — brand or single product note, not a generic ingredient",
        UNCLEAR: "Unclear — cannot classify confidently",
        NONE: "None of these fit",
    }


def build_state_text(row: PairingRow, max_len: int = 3800) -> str:
    text = json.dumps(row.to_entry_dict(), ensure_ascii=False)
    if len(text) <= max_len:
        return text
    return text[: max_len - 3] + "..."


def apply_rules(row: PairingRow) -> list[str]:
    reasons: list[str] = []
    title = row.title.strip()
    lower = title.lower()

    if _CROSS_REF_RE.search(title):
        reasons.append("title_cross_reference")
    if "see also" in lower:
        reasons.append("title_see_also")
    if title.startswith('"') or title.startswith("“"):
        reasons.append("title_leading_quote")
    if "—" in title or "–" in title:
        reasons.append("title_em_dash")
    if "brand:" in lower:
        reasons.append("title_brand")

    non_empty = 0
    placeholder_only = True
    for name, score in row.matches:
        stripped = (name or "").strip()
        if not stripped:
            reasons.append("pairing_empty_name")
            continue
        non_empty += 1
        if stripped and stripped != " ":
            placeholder_only = False
        if len(stripped) > 80:
            reasons.append("pairing_long_name")
        if stripped.lower().startswith("brand:"):
            reasons.append("pairing_brand")
        if "we make" in stripped.lower() or stripped.count(" ") > 12:
            reasons.append("pairing_narrative_prose")
        if _SENTENCE_RE.search(stripped):
            reasons.append("pairing_sentence")

    if non_empty > 0 and placeholder_only:
        reasons.append("stub_placeholder_only")

    if not row.matches and not row.attributes and not row.affinities:
        reasons.append("empty_entry")

    return list(dict.fromkeys(reasons))


def _uncertain_laya(confidence: float | None, probabilities: dict[str, float]) -> bool:
    if confidence is None or confidence < AUTO_ACCEPT:
        return True
    ranked = sorted(probabilities.values(), reverse=True)
    if len(ranked) >= 2 and ranked[0] - ranked[1] < CLOSE_GAP:
        return True
    return False


def classify_row_rules_only(row: PairingRow) -> QaFinding | None:
    rule_reasons = apply_rules(row)
    if not rule_reasons:
        return None
    return QaFinding(
        row=row,
        suggested_action=RULE_ONLY,
        source_layer="rules",
        confidence=None,
        probabilities=None,
        rule_reasons=rule_reasons,
    )


def classify_row_with_laya(row: PairingRow) -> QaFinding | None:
    rule_reasons = apply_rules(row)
    if rule_reasons:
        return QaFinding(
            row=row,
            suggested_action=RULE_ONLY,
            source_layer="rules",
            confidence=None,
            probabilities=None,
            rule_reasons=rule_reasons,
        )

    instructions = _load_few_shot_instructions()
    state = build_state_text(row)
    choice, confidence, probabilities = decide(
        state,
        instructions,
        _laya_criteria(),
    )
    if choice is None:
        choice = UNCLEAR
    if choice not in LAYA_ACTIONS:
        choice = UNCLEAR

    if choice == VALID and not _uncertain_laya(confidence, probabilities):
        return None

    return QaFinding(
        row=row,
        suggested_action=choice,
        source_layer="laya",
        confidence=confidence,
        probabilities=probabilities or None,
        rule_reasons=[],
    )


async def scan_rows(
    rows: list[PairingRow],
    *,
    use_laya: bool,
    on_progress: ProgressCallback | None = None,
) -> list[QaFinding]:
    findings: list[QaFinding] = []
    total = len(rows)
    layer_name = "Layer 1 (rules)" if not use_laya else "Layer 2 (Laya)"

    for index, row in enumerate(rows, start=1):
        if use_laya:
            finding = classify_row_with_laya(row)
        else:
            finding = classify_row_rules_only(row)
        if finding is not None:
            findings.append(finding)
        if on_progress is not None:
            maybe = on_progress(layer_name, index, total, len(findings))
            if maybe is not None:
                await maybe

    return findings