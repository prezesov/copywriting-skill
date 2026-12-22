#!/usr/bin/env python3
"""Strip AI text watermarks, invisible characters, homoglyphs, and forbidden dashes.

Python 3 stdlib only.

Usage:
  strip-watermarks.py < in.txt > out.txt
  strip-watermarks.py FILE
  strip-watermarks.py --in-place FILE
  strip-watermarks.py --check [FILE]
  strip-watermarks.py --report [FILE]
  strip-watermarks.py --json-report [FILE]
  strip-watermarks.py --keep-dashes [FILE]

Exit codes:
  0  Clean (or cleaned successfully)
  1  Watermarks / forbidden dashes detected in --check mode
  2  CLI usage or I/O error
"""

from __future__ import annotations

import argparse
import json
import os
import stat
import sys
import tempfile
import unicodedata
from pathlib import Path

# Invisible / zero-width / bidi / format characters always stripped.
ALWAYS_STRIP_INVISIBLE = frozenset(
    {
        "\u200b",  # ZERO WIDTH SPACE
        "\u200c",  # ZERO WIDTH NON-JOINER
        "\u2060",  # WORD JOINER
        "\ufeff",  # ZERO WIDTH NO-BREAK SPACE / BOM
        "\u180e",  # MONGOLIAN VOWEL SEPARATOR
        "\u00ad",  # SOFT HYPHEN
        "\u200e",  # LEFT-TO-RIGHT MARK
        "\u200f",  # RIGHT-TO-LEFT MARK
        "\u202a",  # LEFT-TO-RIGHT EMBEDDING
        "\u202b",  # RIGHT-TO-LEFT EMBEDDING
        "\u202c",  # POP DIRECTIONAL FORMATTING
        "\u202d",  # LEFT-TO-RIGHT OVERRIDE
        "\u202e",  # RIGHT-TO-LEFT OVERRIDE
        "\u2066",  # LEFT-TO-RIGHT ISOLATE
        "\u2067",  # RIGHT-TO-LEFT ISOLATE
        "\u2068",  # FIRST STRONG ISOLATE
        "\u2069",  # POP DIRECTIONAL ISOLATE
        "\u2061",  # FUNCTION APPLICATION
        "\u2062",  # INVISIBLE TIMES
        "\u2063",  # INVISIBLE SEPARATOR
        "\u2064",  # INVISIBLE PLUS
    }
)

ZWJ = "\u200d"

# Exotic Unicode spaces normalized to plain ASCII space (0x20).
EXOTIC_SPACES = frozenset(
    {
        "\u00a0",  # NO-BREAK SPACE
        "\u202f",  # NARROW NO-BREAK SPACE
        "\u2000",  # EN QUAD
        "\u2001",  # EM QUAD
        "\u2002",  # EN SPACE
        "\u2003",  # EM SPACE
        "\u2004",  # THREE-PER-EM SPACE
        "\u2005",  # FOUR-PER-EM SPACE
        "\u2006",  # SIX-PER-EM SPACE
        "\u2007",  # FIGURE SPACE
        "\u2008",  # PUNCTUATION SPACE
        "\u2009",  # THIN SPACE
        "\u200a",  # HAIR SPACE
        "\u205f",  # MEDIUM MATHEMATICAL SPACE
        "\u3000",  # IDEOGRAPHIC SPACE
        "\u1680",  # OGHAM SPACE MARK
    }
)

# Forbidden typographic dashes normalized to plain ASCII hyphen.
FORBIDDEN_DASHES = frozenset(
    {
        "\u2012",  # FIGURE DASH
        "\u2013",  # EN DASH
        "\u2014",  # EM DASH
        "\u2015",  # HORIZONTAL BAR
    }
)
WIDE_DASHES = frozenset({"\u2014", "\u2015"})

# Cyrillic and Greek homoglyphs mapped to ASCII Latin equivalents.
HOMOGLYPH_MAP: dict[str, str] = {
    # Cyrillic lowercase
    "\u0430": "a",  # а
    "\u0435": "e",  # е
    "\u043e": "o",  # о
    "\u0440": "p",  # р
    "\u0441": "c",  # с
    "\u0445": "x",  # х
    "\u0456": "i",  # і
    "\u0443": "y",  # у
    "\u043a": "k",  # к
    "\u043c": "m",  # м
    "\u0442": "t",  # т
    # Cyrillic uppercase
    "\u0410": "A",  # А
    "\u0412": "B",  # В
    "\u0415": "E",  # Е
    "\u041a": "K",  # К
    "\u041c": "M",  # М
    "\u041d": "H",  # Н
    "\u041e": "O",  # О
    "\u0420": "P",  # Р
    "\u0421": "C",  # С
    "\u0422": "T",  # Т
    "\u0425": "X",  # Х
    # Greek lowercase
    "\u03b1": "a",  # α
    "\u03b5": "e",  # ε
    "\u03bf": "o",  # ο
    "\u03c1": "p",  # ρ
    "\u03bd": "v",  # ν
    # Greek uppercase
    "\u0391": "A",  # Α
    "\u0392": "B",  # Β
    "\u0395": "E",  # Ε
    "\u0397": "H",  # Η
    "\u0399": "I",  # Ι
    "\u039a": "K",  # Κ
    "\u039c": "M",  # Μ
    "\u039d": "N",  # Ν
    "\u039f": "O",  # Ο
    "\u03a1": "P",  # Ρ
    "\u03a4": "T",  # Τ
    "\u03a7": "X",  # Χ
}

def _is_word_char(ch: str) -> bool:
    cat = unicodedata.category(ch)
    return cat.startswith("L") or cat in ("Mn", "Mc")


def _is_unicode_tag(ch: str) -> bool:
    cp = ord(ch)
    return 0xE0000 <= cp <= 0xE007F


def _is_variation_selector(ch: str) -> bool:
    cp = ord(ch)
    return (0xFE00 <= cp <= 0xFE0F) or (0xE0100 <= cp <= 0xE01EF)


def _is_emoji_codepoint(ch: str) -> bool:
    cp = ord(ch)
    return (
        (0x1F000 <= cp <= 0x1FAFF)
        or (0x2600 <= cp <= 0x27BF)
        or (0x2300 <= cp <= 0x23FF)
        or (0x2B00 <= cp <= 0x2BFF)
        or cp in (0x00A9, 0x00AE, 0x203C, 0x2049, 0x2122, 0x2139, 0x3030, 0x303D, 0x3297, 0x3299)
    )


def _is_emoji_modifier(ch: str) -> bool:
    cp = ord(ch)
    return (0x1F3FB <= cp <= 0x1F3FF) or cp in (0xFE0F, 0x20E3)


def _is_latin_letter(ch: str) -> bool:
    if not ch.isalpha():
        return False
    return "LATIN" in unicodedata.name(ch, "")


def _is_cyrillic_or_greek(ch: str) -> bool:
    if not ch.isalpha():
        return False
    name = unicodedata.name(ch, "")
    return "CYRILLIC" in name or "GREEK" in name


def _is_valid_emoji_zwj(text: str, idx: int) -> bool:
    """Return True if ZWJ at idx joins two emoji elements."""
    if idx <= 0 or idx >= len(text) - 1:
        return False
    prev_ch = text[idx - 1]
    next_ch = text[idx + 1]
    prev_ok = _is_emoji_codepoint(prev_ch) or (
        _is_emoji_modifier(prev_ch) and idx >= 2 and _is_emoji_codepoint(text[idx - 2])
    )
    next_ok = _is_emoji_codepoint(next_ch)
    return prev_ok and next_ok


def _is_valid_emoji_vs16(text: str, idx: int) -> bool:
    """Return True if VS16 (U+FE0F) at idx selects emoji presentation on an emoji or keycap."""
    if text[idx] != "\ufe0f" or idx <= 0:
        return False
    prev_ch = text[idx - 1]
    if _is_emoji_codepoint(prev_ch):
        return True
    if prev_ch in "0123456789#*" and idx + 1 < len(text) and text[idx + 1] == "\u20e3":
        return True
    return False


def _replace_homoglyphs(text: str) -> tuple[str, int]:
    """Replace Cyrillic/Greek homoglyphs inside Latin/Polish words only."""
    replaced = 0
    out: list[str] = []
    n = len(text)
    i = 0
    while i < n:
        if not _is_word_char(text[i]):
            out.append(text[i])
            i += 1
            continue
        start = i
        while i < n and _is_word_char(text[i]):
            i += 1
        token = text[start:i]
        has_latin = any(_is_latin_letter(c) for c in token)
        if not has_latin or any(
            _is_cyrillic_or_greek(c) and c not in HOMOGLYPH_MAP for c in token
        ):
            out.append(token)
            continue
        for c in token:
            if c in HOMOGLYPH_MAP:
                out.append(HOMOGLYPH_MAP[c])
                replaced += 1
            else:
                out.append(c)
    return "".join(out), replaced


def clean_text(text: str, *, keep_dashes: bool = False) -> tuple[str, dict[str, int]]:
    """Strip watermarks and normalize text. Returns (cleaned_text, counts_by_category)."""
    counts: dict[str, int] = {
        "invisible": 0,
        "unicode_tags": 0,
        "variation_selectors": 0,
        "exotic_spaces": 0,
        "homoglyphs": 0,
        "dashes": 0,
    }

    cleaned_lines: list[str] = []
    for line in text.splitlines(keepends=True):
        # Preserve original line ending (\n, \r\n, or empty).
        if line.endswith("\r\n"):
            body, ending = line[:-2], "\r\n"
        elif line.endswith("\n"):
            body, ending = line[:-1], "\n"
        elif line.endswith("\r"):
            body, ending = line[:-1], "\r"
        else:
            body, ending = line, ""

        out: list[str] = []
        n = len(body)
        seen_non_space = False
        collapse_next_space = False
        for i, ch in enumerate(body):
            if _is_unicode_tag(ch):
                counts["unicode_tags"] += 1
                if seen_non_space and out and out[-1] == " ":
                    collapse_next_space = True
                continue
            if _is_variation_selector(ch):
                if _is_valid_emoji_vs16(body, i):
                    out.append(ch)
                    collapse_next_space = False
                else:
                    counts["variation_selectors"] += 1
                    if seen_non_space and out and out[-1] == " ":
                        collapse_next_space = True
                continue
            if ch == ZWJ:
                if _is_valid_emoji_zwj(body, i):
                    out.append(ch)
                    collapse_next_space = False
                else:
                    counts["invisible"] += 1
                    if seen_non_space and out and out[-1] == " ":
                        collapse_next_space = True
                continue
            if ch in ALWAYS_STRIP_INVISIBLE:
                counts["invisible"] += 1
                if seen_non_space and out and out[-1] == " ":
                    collapse_next_space = True
                continue
            if ch in EXOTIC_SPACES:
                counts["exotic_spaces"] += 1
                if collapse_next_space:
                    continue
                out.append(" ")
                continue
            if not keep_dashes and ch in FORBIDDEN_DASHES:
                counts["dashes"] += 1
                collapse_next_space = False
                prev_ch = body[i - 1] if i > 0 else ""
                next_ch = body[i + 1] if i + 1 < n else ""
                if (
                    ch in WIDE_DASHES
                    and prev_ch
                    and next_ch
                    and not prev_ch.isspace()
                    and not next_ch.isspace()
                ):
                    out.append(" - ")
                else:
                    out.append("-")
                seen_non_space = True
                continue
            if ch == " " and collapse_next_space:
                continue
            collapse_next_space = False
            if ch not in (" ", "\t"):
                seen_non_space = True
            out.append(ch)

        line_str = "".join(out)
        line_str, homoglyph_hits = _replace_homoglyphs(line_str)
        counts["homoglyphs"] += homoglyph_hits

        cleaned_lines.append(line_str + ending)

    return "".join(cleaned_lines), counts


def _format_report(counts: dict[str, int], *, as_json: bool = False) -> str:
    total = sum(counts.values())
    if as_json:
        payload = {"total": total, "categories": counts}
        return json.dumps(payload, ensure_ascii=True)
    if total == 0:
        return "strip-watermarks: clean (0 artifacts)"
    parts = [f"{k}={v}" for k, v in counts.items() if v > 0]
    return f"strip-watermarks: {total} artifact(s) ({', '.join(parts)})"


def _atomic_write(path: Path, content: str) -> None:
    mode = None
    try:
        mode = stat.S_IMODE(path.stat().st_mode)
    except OSError:
        pass
    fd, tmp_name = tempfile.mkstemp(prefix=".strip-wm-", dir=str(path.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
            f.write(content)
        if mode is not None:
            os.chmod(tmp_path, mode)
        os.replace(tmp_path, path)
    except Exception:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Strip AI text watermarks, invisible chars, homoglyphs, and forbidden dashes."
    )
    parser.add_argument(
        "file",
        nargs="?",
        help="Input file path (reads from stdin if omitted).",
    )
    parser.add_argument(
        "--in-place",
        action="store_true",
        help="Atomically overwrite FILE with cleaned text.",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Check mode: exit 0 if clean, exit 1 if any watermark/artifact/forbidden dash found.",
    )
    parser.add_argument(
        "--report",
        action="store_true",
        help="Print artifact counts summary to stderr.",
    )
    parser.add_argument(
        "--json-report",
        action="store_true",
        help="Print artifact counts as JSON to stderr.",
    )
    parser.add_argument(
        "--keep-dashes",
        action="store_true",
        help="Do not normalize or flag em/en/figure/horizontal dashes.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.in_place and args.check:
        print("strip-watermarks: --in-place and --check cannot be combined", file=sys.stderr)
        return 2
    if args.in_place and not args.file:
        print("strip-watermarks: --in-place requires a FILE argument", file=sys.stderr)
        return 2

    target_path: Path | None = None
    try:
        if args.file:
            target_path = Path(args.file).resolve() if args.in_place else Path(args.file)
            with open(target_path, "r", encoding="utf-8", newline="") as f:
                text = f.read()
        else:
            text = sys.stdin.read()
    except (OSError, UnicodeDecodeError) as exc:
        print(f"strip-watermarks: cannot read input: {exc}", file=sys.stderr)
        return 2

    cleaned, counts = clean_text(text, keep_dashes=args.keep_dashes)
    total = sum(counts.values())

    if args.check:
        print(_format_report(counts, as_json=args.json_report), file=sys.stderr)
        return 1 if total > 0 else 0

    if args.report or args.json_report:
        print(_format_report(counts, as_json=args.json_report), file=sys.stderr)

    if args.in_place:
        assert target_path is not None
        try:
            _atomic_write(target_path, cleaned)
        except OSError as exc:
            print(f"strip-watermarks: cannot write {target_path}: {exc}", file=sys.stderr)
            return 2
    else:
        sys.stdout.write(cleaned)

    return 0


if __name__ == "__main__":
    sys.exit(main())
