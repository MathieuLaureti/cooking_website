"""Unit tests for server/scripts/flavor/Extractor.py helpers."""

import sys
from pathlib import Path

EXTRACTOR_DIR = Path(__file__).resolve().parent.parent / "scripts" / "flavor"
if str(EXTRACTOR_DIR) not in sys.path:
    sys.path.insert(0, str(EXTRACTOR_DIR))

from Extractor import (  # noqa: E402
    _is_page_break,
    _is_tips_box_x,
    title_line_continues,
)


def test_title_line_continues_and_or():
    assert title_line_continues("APPLES (and APPLE CIDER, APPLE JUICE and/or") is True


def test_tips_box_x_range():
    assert _is_tips_box_x(75.6) is True
    assert _is_tips_box_x(72.0) is False


def test_page_break_detection():
    assert _is_page_break(84.3, 762.7) is True
    assert _is_page_break(709.4, 677.7) is False