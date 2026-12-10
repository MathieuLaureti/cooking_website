"""Extract pairing entries from Flavor Bible PDFs using PyMuPDF layout spans."""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

import fitz  # PyMuPDF

SCRIPT_DIR = Path(__file__).resolve().parent


@dataclass(frozen=True)
class PdfLine:
    line_id: int
    page: int
    spans: list[dict]


def last_pdf_line_id(pdf_path: Path) -> int:
    last = 0
    for line in iter_pdf_lines(pdf_path):
        last = line.line_id
    return last


def iter_pdf_lines(pdf_path: Path) -> Iterator[PdfLine]:
    doc = fitz.open(pdf_path)
    line_id = 0
    for page_num in range(doc.page_count):
        page = doc.load_page(page_num)
        for block in page.get_text("dict")["blocks"]:
            if "lines" not in block:
                continue
            for line in block["lines"]:
                if not line:
                    continue
                line_id += 1
                yield PdfLine(line_id=line_id, page=page_num + 1, spans=line["spans"])


def _line_text(spans: list[dict]) -> str:
    return "".join(s["text"] for s in spans)


def _first_span(spans: list[dict]) -> dict:
    return spans[0] if spans else {}


def dump_spans(
    pdf_path: Path,
    out_path: Path,
    *,
    from_line: int = 1,
    to_line: int | None = None,
    limit: int | None = None,
    candidates_only: bool = False,
    summarize: bool = True,
) -> int:
    """Write TSV of first-span layout per PDF line (for tuning start/stop and x/size rules)."""
    sizes: Counter[float] = Counter()
    xs: Counter[float] = Counter()
    title_sizes = {16.0, 16.6}
    title_x = set(DEFAULT_TITLE_X)
    first_title_line: int | None = None
    written = 0
    last_line_seen = 0

    with out_path.open("w", encoding="utf-8") as out:
        out.write("line_id\tpage\tsize\tx\ty\tflags\ttext\n")
        for line in iter_pdf_lines(pdf_path):
            last_line_seen = line.line_id
            if line.line_id < from_line:
                continue
            if to_line is not None and line.line_id > to_line:
                break

            span = _first_span(line.spans)
            text = _line_text(line.spans).replace("\t", " ").replace("\n", " ").strip()
            if not span:
                continue

            size = round(span["size"], 1)
            origin = span["origin"]
            x = round(origin[0], 1)
            y = round(origin[1], 1)
            flags = span["flags"]

            sizes[size] += 1
            xs[x] += 1

            is_candidate = size in title_sizes and x in title_x
            if is_candidate and first_title_line is None and text:
                first_title_line = line.line_id

            if candidates_only and not is_candidate:
                continue

            out.write(f"{line.line_id}\t{line.page}\t{size}\t{x}\t{y}\t{flags}\t{text}\n")
            written += 1
            if limit is not None and written >= limit:
                break

    if summarize:
        print(f"PDF: {pdf_path.name}")
        print(f"Total PDF lines: {last_line_seen}")
        print(f"Dumped rows: {written} -> {out_path}")
        if first_title_line is not None:
            print(f"First title-sized line (size 16/16.6, x 71.9/72): line {first_title_line}")
        else:
            print("No lines matched classic title geometry (16/16.6 pt @ x 71.9/72).")
        print("Top font sizes:", ", ".join(f"{s}({n})" for s, n in sizes.most_common(12)))
        print("Top x origins:", ", ".join(f"{x}({n})" for x, n in xs.most_common(12)))

    return written


TITLE_SIZES = {16.0, 16.6}
DEFAULT_TITLE_X = frozenset({71.9, 72.0})

ATTRIBUTE_LABELS = (
    "Season:",
    "Taste:",
    "Flavor:",
    "Botanical relatives:",
    "Function:",
    "Weight:",
    "Volume:",
    "Techniques:",
    "tips:",
    "Tip:",
    "Tips:",
    "What it is:",
    "What they are:",
    "Possible substitutes:",
    "Calories:",
    "Nutritional profile:",
    "Gluten-free:",
    "Protein:",
    "Brands:",
    "Timing:",
    "Ratio:",
)

# Vegetarian PDF: ~17pt between wrapped lines; ~32pt before pairings or Flavor Affinities.
VEG_LINE_GAP_MAX = 22.0
VEG_SECTION_GAP_MIN = 27.0
TIPS_BOX_X_MIN = 74.0
TIPS_BOX_X_MAX = 78.5
PAGE_BREAK_Y_DELTA = 100.0
TIPS_ATTRIBUTE_KEYS = frozenset({"Tips", "Tip", "tips"})
BODY_SIZE = 14.4
TITLE_TYPO_FLAGS = frozenset({16})
# Vegetarian Bible ingredient titles (green or occasional black first line)
VEG_TITLE_COLORS = frozenset({0, 6_720_036})
WRAP_INDENT_X_MIN = 79.5
TITLE_LINE_GAP_MAX = 25.0


def _is_tips_box_x(x: float) -> bool:
    return TIPS_BOX_X_MIN <= x <= TIPS_BOX_X_MAX


def _is_page_break(y: float, last_body_y: float | None) -> bool:
    return last_body_y is not None and y < last_body_y - PAGE_BREAK_Y_DELTA


def title_line_continues(text: str) -> bool:
    """Punctuation heuristic for classic edition; vegetarian uses layout titles."""
    stripped = text.rstrip()
    return bool(
        stripped.endswith(",")
        or stripped.endswith(" and")
        or stripped.endswith(" or")
        or stripped.endswith("and/or")
        or stripped.endswith(" and/or")
        or stripped.endswith("(see also")
        or stripped.endswith("see also")
    )


def _is_title_typography(
    size: float,
    flags: int,
    x: float,
    profile: EditionProfile,
    *,
    color: int | None = None,
) -> bool:
    if size not in TITLE_SIZES or x not in profile.title_x:
        return False
    if profile.attributes_two_span:
        return _title_flags_ok(flags, x, profile)
    if flags not in TITLE_TYPO_FLAGS:
        return False
    if color is not None and color not in VEG_TITLE_COLORS:
        return False
    return True


def _is_wrap_continuation(size: float, flags: int, x: float) -> bool:
    """Indented body line (tab) continuing previous pairing or affinity text."""
    return (
        abs(size - BODY_SIZE) < 0.05
        and flags == 4
        and x >= WRAP_INDENT_X_MIN
        and not _is_tips_box_x(x)
    )


def _merge_ingredient_row(rows: list, name: str, strength: int, *, continuation: bool) -> None:
    if continuation and rows:
        prev_name, prev_strength = rows[-1]
        rows[-1] = [f"{prev_name} {name}".strip(), max(prev_strength, strength)]
    else:
        rows.append([name, strength])


def _merge_affinity_line(lines: list[str], text: str, *, continuation: bool) -> None:
    if continuation and lines:
        lines[-1] = f"{lines[-1]} {text}".strip()
    else:
        lines.append(text)


@dataclass(frozen=True)
class EditionProfile:
    name: str
    default_start_line: int
    default_end_line: int
  # classic: pairings at x=100.8; vegetarian: main column ~72
    title_x: frozenset[float] = DEFAULT_TITLE_X
    body_x_exact: frozenset[float] = frozenset({100.8})
    body_x_range: tuple[float, float] | None = None
    title_any_flags: bool = False
    merge_multiline_titles: bool = False
    attributes_two_span: bool = True
    skip_sizes: frozenset[float] = frozenset()
    skip_dishes_block: bool = False


EDITIONS: dict[str, EditionProfile] = {
    "classic": EditionProfile(
        name="classic",
        default_start_line=1359,
        default_end_line=36972,
        body_x_exact=frozenset({100.8}),
        title_any_flags=False,
        attributes_two_span=True,
    ),
    "vegetarian": EditionProfile(
        name="vegetarian",
        default_start_line=4685,
        default_end_line=49791,
        title_x=frozenset({71.9, 72.0, 84.2, 86.4}),
        body_x_exact=frozenset(),
        body_x_range=(71.0, 92.0),
        title_any_flags=True,
        merge_multiline_titles=True,
        attributes_two_span=False,
        skip_sizes=frozenset({10.8}),
        skip_dishes_block=True,
    ),
}


def _body_x_match(x: float, profile: EditionProfile) -> bool:
    if profile.body_x_exact and x in profile.body_x_exact:
        return True
    if profile.body_x_range:
        lo, hi = profile.body_x_range
        return lo <= x <= hi
    return False


def _title_flags_ok(flags: int, x: float, profile: EditionProfile) -> bool:
    if profile.title_any_flags:
        return True
    return flags == 20 or x == 71.9


def _is_attribute_line(text: str, *, two_span: bool) -> bool:
    if two_span:
        return text in ATTRIBUTE_LABELS
    return any(text.startswith(label) for label in ATTRIBUTE_LABELS)


def _parse_attribute_line(line_text: str) -> tuple[str, str] | None:
    for label in ATTRIBUTE_LABELS:
        if line_text.startswith(label):
            key = label.replace(":", "").strip()
            value = line_text[len(label) :].strip()
            return key, value
    return None


def _append_attribute_value(ingredient: dict, key: str, extra: str) -> None:
    extra = extra.strip()
    if not extra:
        return
    prev = ingredient.get(key, "")
    ingredient[key] = f"{prev} {extra}".strip() if prev else extra


def _store_attribute(ingredient: dict, text: str, spans: list[dict], *, two_span: bool) -> None:
    if two_span and text in ATTRIBUTE_LABELS:
        key = text.replace(":", "")
        ingredient[key] = spans[1]["text"] if len(spans) > 1 else ""
        return
    for label in ATTRIBUTE_LABELS:
        if text.startswith(label):
            key = label.replace(":", "").strip()
            value = text[len(label) :].strip()
            if not value and len(spans) > 1:
                value = _line_text(spans[1:])
            ingredient[key] = value
            return


class Extractor:
    def __init__(
        self,
        pdf_path: Path,
        out_path: Path,
        *,
        start_line: int,
        end_line: int,
        profile: EditionProfile,
    ):
        self.pdf_path = pdf_path
        self.out_path = out_path
        self.start_line = start_line
        self.end_line = end_line
        self.profile = profile
        self.initialize()

    def initialize(self) -> None:
        first = True
        ingredient: dict | None = None
        ingredient_list: list = []
        afinity_list: list = []
        avoid_list: list = []
        data: list = []
        exception_list = ["BASS, STRIPED Weight: medium", "apples"]
        phase = 0
        last = ""
        skip_dishes = False
        title_parts: list[str] = []
        last_body_y: float | None = None
        open_attr_key: str | None = None
        profile = self.profile

        def flush_ingredient() -> None:
            nonlocal ingredient, ingredient_list, afinity_list, avoid_list, first
            if not first:
                if afinity_list and ingredient is not None:
                    ingredient["Afinities"] = afinity_list
                if ingredient_list and ingredient is not None:
                    ingredient["Ingredient"] = ingredient_list
                if avoid_list and ingredient is not None:
                    ingredient["Avoid"] = avoid_list
            else:
                first = False
            if ingredient is not None:
                data.append(ingredient)
            ingredient_list = []
            afinity_list = []
            avoid_list = []

        def maybe_title(line_text: str, title_text: str) -> str:
            if self.is_title(title_text):
                return title_text
            if self.is_title(last + title_text):
                return title_text
            if line_text in exception_list:
                return line_text
            return ""

        def join_title_parts() -> str:
            return " ".join(p.strip() for p in title_parts if p.strip())

        def begin_entry(title: str) -> None:
            nonlocal ingredient, phase, skip_dishes, title_parts, last_body_y, open_attr_key
            if profile.skip_dishes_block:
                skip_dishes = False
            print(title)
            flush_ingredient()
            ingredient = {"title": title}
            phase = 2
            title_parts = []
            last_body_y = None
            open_attr_key = None

        def flush_title_run() -> bool:
            nonlocal title_parts
            if not title_parts:
                return False
            combined = join_title_parts()
            title_parts = []
            title = maybe_title(combined, combined) or combined.strip()
            if not title:
                return False
            begin_entry(title)
            return True

        for line in iter_pdf_lines(self.pdf_path):
            if line.line_id < self.start_line:
                continue
            if line.line_id > self.end_line:
                break

            all_item = line.spans
            if not all_item:
                continue
            item = all_item[0]
            flags = item["flags"]
            span_color = int(item.get("color", 0))
            size = round(item["size"], 1)
            text = item["text"]
            origin = item["origin"]
            x = round(origin[0], 1)
            y = round(origin[1], 1)
            line_text = _line_text(all_item).strip()

            if profile.skip_sizes and size in profile.skip_sizes:
                continue
            if line_text.startswith("["):
                continue

            if profile.merge_multiline_titles and not profile.attributes_two_span:
                if _is_title_typography(size, flags, x, profile, color=span_color):
                    title_parts.append(line_text)
                    last = text
                    continue
                if title_parts:
                    flush_title_run()
            else:
                is_title_line = size in TITLE_SIZES and x in profile.title_x
                if is_title_line and _title_flags_ok(flags, x, profile):
                    if profile.merge_multiline_titles:
                        title_parts.append(line_text)
                        if title_line_continues(line_text):
                            last = text
                            continue
                        combined = join_title_parts()
                        title = maybe_title(combined, combined) or combined.strip()
                        if title:
                            begin_entry(title)
                            last = text
                            continue
                    else:
                        title = maybe_title(line_text, text)
                        if title:
                            begin_entry(title)
                            last = text
                            continue

            if profile.skip_dishes_block and skip_dishes:
                continue
            if profile.skip_dishes_block and line_text == "Dishes":
                skip_dishes = True
                continue

            if not _body_x_match(x, profile):
                last = text
                continue

            y_gap = (y - last_body_y) if last_body_y is not None else 0.0

            if phase == 2 and not profile.attributes_two_span:
                parsed_attr = _parse_attribute_line(line_text)
                if parsed_attr:
                    open_attr_key, value = parsed_attr
                    if value:
                        ingredient[open_attr_key] = value
                    else:
                        ingredient.setdefault(open_attr_key, "")
                elif _is_page_break(y, last_body_y):
                    phase = 3
                    open_attr_key = None
                elif last_body_y is not None and y_gap >= VEG_SECTION_GAP_MIN:
                    phase = 3
                    open_attr_key = None
                elif open_attr_key and (
                    flags == 4
                    or (
                        _is_tips_box_x(x)
                        and open_attr_key in TIPS_ATTRIBUTE_KEYS
                        and last_body_y is not None
                        and y_gap <= VEG_LINE_GAP_MAX
                    )
                ):
                    _append_attribute_value(ingredient, open_attr_key, line_text)
                elif open_attr_key:
                    phase = 3
                    open_attr_key = None
                else:
                    phase = 3
                    open_attr_key = None

                if phase == 2:
                    last_body_y = y
                    last = text
                    continue

            elif phase == 2 and profile.attributes_two_span:
                if _is_attribute_line(text, two_span=True):
                    _store_attribute(ingredient, text, all_item, two_span=True)
                else:
                    phase = 3

            if phase == 3:
                strenght = 1
                if flags == 20:
                    strenght = 2
                    if text.isupper():
                        strenght = 3
                        if "*" in text:
                            strenght = 4
                name = _line_text(all_item) if len(all_item) != 1 else text
                if name == "AVOID":
                    phase = 4
                    open_attr_key = None
                elif name == "Flavor Affinities":
                    phase = 5
                    open_attr_key = None
                else:
                    _merge_ingredient_row(
                        ingredient_list,
                        name,
                        strenght,
                        continuation=_is_wrap_continuation(size, flags, x),
                    )
            elif phase == 4:
                if line_text != "Flavor Affinities":
                    avoid_list.append(line_text)
                else:
                    phase = 5
            elif phase == 5:
                if line_text and line_text != "Flavor Affinities":
                    _merge_affinity_line(
                        afinity_list,
                        line_text,
                        continuation=_is_wrap_continuation(size, flags, x),
                    )

            last_body_y = y
            last = text

        flush_title_run()
        flush_ingredient()
        ingredient = None

        with self.out_path.open("w", encoding="utf-8") as file:
            json.dump(data, file, indent=4)
        print(f"Wrote {len(data)} entries to {self.out_path} [{profile.name}]")

    @staticmethod
    def remove_parentheses(string: str) -> str:
        return re.sub(r"\(.*?\)", "", string).strip()

    def is_title(self, input_string: str) -> bool:
        cleaned_string = input_string.replace(",", "").replace("—", "")
        while True:
            next_string = re.sub(r"\([^()]*\)", "", cleaned_string)
            if next_string == cleaned_string:
                break
            cleaned_string = next_string
        cleaned_string = re.sub(r"\s+", " ", cleaned_string).strip(" .-/")
        if not cleaned_string:
            return False
        letters = [c for c in cleaned_string if c.isalpha()]
        if not letters:
            return False
        upper = sum(1 for c in letters if c.isupper())
        return upper / len(letters) >= 0.85


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Extract pairings from a Flavor Bible PDF.")
    parser.add_argument(
        "--pdf",
        type=Path,
        default=SCRIPT_DIR / "bible.pdf",
        help="Input PDF (default: bible.pdf next to this script)",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Output JSON (default: data_<pdf-stem>.json next to this script)",
    )
    parser.add_argument(
        "--edition",
        choices=sorted(EDITIONS),
        default="classic",
        help="PDF layout profile (sets default line window and x/column rules)",
    )
    parser.add_argument(
        "--start-line",
        type=int,
        default=None,
        help="First line id to parse (default: per --edition)",
    )
    parser.add_argument(
        "--end-line",
        type=int,
        default=None,
        help="Last line id to parse (default: per --edition)",
    )
    parser.add_argument(
        "--dump-spans",
        action="store_true",
        help="Write TSV layout dump instead of extracting JSON",
    )
    parser.add_argument(
        "--dump-out",
        type=Path,
        default=None,
        help="TSV path for --dump-spans (default: spans_<pdf-stem>.tsv)",
    )
    parser.add_argument(
        "--from-line",
        type=int,
        default=1,
        help="Dump: first line id (inclusive)",
    )
    parser.add_argument(
        "--to-line",
        type=int,
        default=None,
        help="Dump: last line id (inclusive)",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Dump: max rows to write",
    )
    parser.add_argument(
        "--candidates-only",
        action="store_true",
        help="Dump: only lines matching classic title size/x",
    )
    parser.add_argument(
        "--no-summarize",
        action="store_true",
        help="Dump: skip stderr summary",
    )
    args = parser.parse_args()
    pdf_path = args.pdf.expanduser().resolve()
    if not pdf_path.is_file():
        raise SystemExit(f"PDF not found: {pdf_path}")

    if args.dump_spans:
        dump_out = args.dump_out
        if dump_out is None:
            dump_out = SCRIPT_DIR / f"spans_{pdf_path.stem}.tsv"
        else:
            dump_out = dump_out.expanduser().resolve()
        dump_spans(
            pdf_path,
            dump_out,
            from_line=args.from_line,
            to_line=args.to_line,
            limit=args.limit,
            candidates_only=args.candidates_only,
            summarize=not args.no_summarize,
        )
    else:
        out_path = args.out
        if out_path is None:
            out_path = SCRIPT_DIR / f"data_{pdf_path.stem}.json"
        else:
            out_path = out_path.expanduser().resolve()
        profile = EDITIONS[args.edition]
        start_line = (
            args.start_line if args.start_line is not None else profile.default_start_line
        )
        end_line = args.end_line if args.end_line is not None else profile.default_end_line
        if end_line <= 0:
            end_line = last_pdf_line_id(pdf_path)
        Extractor(
            pdf_path,
            out_path,
            start_line=start_line,
            end_line=end_line,
            profile=profile,
        )