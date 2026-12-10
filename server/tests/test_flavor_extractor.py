"""Unit tests for server/scripts/flavor/Extractor.py helpers."""

import sys
from pathlib import Path

EXTRACTOR_DIR = Path(__file__).resolve().parent.parent / "scripts" / "flavor"
if str(EXTRACTOR_DIR) not in sys.path:
    sys.path.insert(0, str(EXTRACTOR_DIR))

from Extractor import (  # noqa: E402
    EDITIONS,
    _is_page_break,
    _is_title_typography,
    _is_tips_box_x,
    _is_wrap_continuation,
    _merge_affinity_line,
    _merge_ingredient_row,
    title_line_continues,
)

VEG = EDITIONS["vegetarian"]


def test_title_line_continues_and_or():
    assert title_line_continues("APPLES (and APPLE CIDER, APPLE JUICE and/or") is True


def test_title_typography_vegetarian():
    assert _is_title_typography(16.6, 16, 72.0, VEG) is True
    assert _is_title_typography(16.6, 16, 84.2, VEG) is True
    assert _is_title_typography(16.6, 16, 72.0, VEG) and _is_title_typography(
        16.6, 16, 72.0, VEG
    )
    assert _is_title_typography(14.4, 20, 72.0, VEG) is False


def test_wrap_continuation_indent():
    assert _is_wrap_continuation(14.4, 4, 86.4) is True
    assert _is_wrap_continuation(14.4, 4, 72.0) is False
    assert _is_wrap_continuation(14.4, 20, 86.4) is False
    assert _is_wrap_continuation(14.4, 4, 75.6) is False


def test_merge_ingredient_and_affinity():
    rows: list = []
    _merge_ingredient_row(rows, "CHEESE, e.g., Pecorino", 3, continuation=False)
    _merge_ingredient_row(rows, "Romano, ricotta", 1, continuation=True)
    assert rows == [["CHEESE, e.g., Pecorino Romano, ricotta", 3]]

    aff: list[str] = []
    _merge_affinity_line(aff, "a + b +", continuation=False)
    _merge_affinity_line(aff, "Parmesan cheese", continuation=True)
    assert aff == ["a + b + Parmesan cheese"]


def test_tips_box_x_range():
    assert _is_tips_box_x(75.6) is True
    assert _is_tips_box_x(72.0) is False


def test_page_break_detection():
    assert _is_page_break(84.3, 762.7) is True
    assert _is_page_break(709.4, 677.7) is False