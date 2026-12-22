#!/usr/bin/env python3
"""Unit tests for strip-watermarks.py."""

from __future__ import annotations

import importlib.machinery
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT_PATH = Path(__file__).resolve().parent / "strip-watermarks.py"


def _load_module():
    loader = importlib.machinery.SourceFileLoader("strip_watermarks", str(SCRIPT_PATH))
    spec = importlib.util.spec_from_loader("strip_watermarks", loader)
    assert spec is not None
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


sw = _load_module()


class StripWatermarksUnitTest(unittest.TestCase):
    def test_polish_diacritics_preserved(self) -> None:
        sample = "zażółć gęślą jaźń, ZAŻÓŁĆ GĘŚLĄ JAŹŃ.\n"
        cleaned, counts = sw.clean_text(sample)
        self.assertEqual(cleaned, sample)
        self.assertEqual(sum(counts.values()), 0)

    def test_invisible_chars_stripped(self) -> None:
        sample = "\ufeffSłowo\u200bz\u200cwodnym\u2060znakiem\u00adtest\u200e\u202e\u2066\u2061\u180e"
        cleaned, counts = sw.clean_text(sample)
        self.assertEqual(cleaned, "Słowozwodnymznakiemtest")
        self.assertEqual(counts["invisible"], 10)

    def test_zwj_stripped_in_text_preserved_in_emoji(self) -> None:
        sample = "te\u200dst \U0001f468\u200d\U0001f469\u200d\U0001f467 \U0001f3f3\ufe0f\u200d\U0001f308 ok"
        cleaned, counts = sw.clean_text(sample)
        self.assertEqual(
            cleaned,
            "test \U0001f468\u200d\U0001f469\u200d\U0001f467 \U0001f3f3\ufe0f\u200d\U0001f308 ok",
        )
        self.assertEqual(counts["invisible"], 1)

    def test_unicode_tags_stripped(self) -> None:
        tag_payload = "".join(chr(0xE0000 + ord(c)) for c in "ai-wm")
        sample = f"Tekst{tag_payload} czysty."
        cleaned, counts = sw.clean_text(sample)
        self.assertEqual(cleaned, "Tekst czysty.")
        self.assertEqual(counts["unicode_tags"], len(tag_payload))

    def test_variation_selectors_stealth_stripped_emoji_preserved(self) -> None:
        sample = "a\ufe00b\ufe0fc\U000e0100 \u2764\ufe0f"
        cleaned, counts = sw.clean_text(sample)
        self.assertEqual(cleaned, "abc \u2764\ufe0f")
        self.assertEqual(counts["variation_selectors"], 3)

    def test_exotic_spaces_normalized(self) -> None:
        sample = "jeden\u00a0dwa\u202ftrzy\u2003cztery\u3000pięć"
        cleaned, counts = sw.clean_text(sample)
        self.assertEqual(cleaned, "jeden dwa trzy cztery pięć")
        self.assertEqual(counts["exotic_spaces"], 4)

    def test_homoglyphs_replaced_only_inside_latin_words(self) -> None:
        # Cyrillic 'о' (U+043E) and 'а' (U+0430) inside Polish words, plus Greek 'α' (U+03B1)
        # Pure Cyrillic word 'кот' and 'привет', pure Greek 'α' must stay intact.
        sample = "k\u043et r\u0430port st\u03b1rt \u043a\u043e\u0442 \u043f\u0440\u0438\u0432\u0435\u0442 \u03b1 = 0.05"
        cleaned, counts = sw.clean_text(sample)
        self.assertEqual(cleaned, "kot raport start \u043a\u043e\u0442 \u043f\u0440\u0438\u0432\u0435\u0442 \u03b1 = 0.05")
        self.assertEqual(counts["homoglyphs"], 3)

    def test_homoglyph_adjacent_to_polish_diacritic(self) -> None:
        # 'ż' + Cyrillic 'о' + 'łć'
        sample = "\u017c\u043e\u0142\u0107"
        cleaned, counts = sw.clean_text(sample)
        self.assertEqual(cleaned, "\u017co\u0142\u0107")
        self.assertEqual(counts["homoglyphs"], 1)

    def test_forbidden_dashes_default_and_keep_dashes(self) -> None:
        sample = "Pierwszy\u2014drugi, 2020\u20132026, trzeci \u2014 czwarty, fig\u2012dash, bar\u2015bar."
        cleaned, counts = sw.clean_text(sample)
        self.assertEqual(
            cleaned,
            "Pierwszy - drugi, 2020-2026, trzeci - czwarty, fig-dash, bar - bar.",
        )
        self.assertEqual(counts["dashes"], 5)

        kept, kept_counts = sw.clean_text(sample, keep_dashes=True)
        self.assertEqual(kept, sample)
        self.assertEqual(kept_counts["dashes"], 0)

    def test_double_space_cleanup_preserves_indentation(self) -> None:
        sample = "    wcięcie \u200b po spacji  \n\n  drugi akapit\n"
        cleaned, counts = sw.clean_text(sample)
        self.assertEqual(cleaned, "    wcięcie po spacji  \n\n  drugi akapit\n")
        self.assertEqual(counts["invisible"], 1)

    def test_decomposed_polish_diacritic_with_homoglyph(self) -> None:
        # NFD 'ż' (z + U+0307) followed by Cyrillic 'о' (U+043E)
        sample = "z\u0307\u043e\u0142\u0107"
        cleaned, counts = sw.clean_text(sample)
        self.assertEqual(cleaned, "z\u0307o\u0142\u0107")
        self.assertEqual(counts["homoglyphs"], 1)


class StripWatermarksCLITest(unittest.TestCase):
    def _run(self, args: list[str], stdin_data: str | None = None) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(SCRIPT_PATH), *args],
            input=stdin_data,
            text=True,
            capture_output=True,
            check=False,
        )

    def test_stdin_to_stdout(self) -> None:
        res = self._run([], stdin_data="Cześć\u200b świecie\u2014test\n")
        self.assertEqual(res.returncode, 0)
        self.assertEqual(res.stdout, "Cześć świecie - test\n")

    def test_check_mode_exit_codes(self) -> None:
        clean_res = self._run(["--check"], stdin_data="Czysty tekst po polsku.\n")
        self.assertEqual(clean_res.returncode, 0)
        self.assertIn("clean", clean_res.stderr)

        dirty_res = self._run(["--check"], stdin_data="Tekst\u200b z ukrytym znakiem.\n")
        self.assertEqual(dirty_res.returncode, 1)
        self.assertIn("invisible=1", dirty_res.stderr)

        dash_res = self._run(["--check"], stdin_data="A \u2014 B\n")
        self.assertEqual(dash_res.returncode, 1)
        self.assertIn("dashes=1", dash_res.stderr)

        dash_keep_res = self._run(["--check", "--keep-dashes"], stdin_data="A \u2014 B\n")
        self.assertEqual(dash_keep_res.returncode, 0)

    def test_in_place_and_json_report(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "sample.txt"
            p.write_text("Słowo\u00a0z\u200bznak\u043em\u20131\n", encoding="utf-8")

            res = self._run(["--in-place", "--json-report", str(p)])
            self.assertEqual(res.returncode, 0)
            self.assertEqual(res.stdout, "")
            self.assertEqual(p.read_text(encoding="utf-8"), "Słowo zznakom-1\n")

            report = json.loads(res.stderr.strip())
            self.assertEqual(report["total"], 4)
            self.assertEqual(report["categories"]["exotic_spaces"], 1)
            self.assertEqual(report["categories"]["invisible"], 1)
            self.assertEqual(report["categories"]["homoglyphs"], 1)
            self.assertEqual(report["categories"]["dashes"], 1)

            chk = self._run(["--check", str(p)])
            self.assertEqual(chk.returncode, 0)

    def test_file_to_stdout_and_report(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "in.txt"
            p.write_text("Test\u200b linii\u2014ok\n", encoding="utf-8")
            res = self._run(["--report", str(p)])
            self.assertEqual(res.returncode, 0)
            self.assertEqual(res.stdout, "Test linii - ok\n")
            self.assertIn("invisible=1", res.stderr)
            self.assertIn("dashes=1", res.stderr)

    def test_in_place_preserves_symlink_and_crlf(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            real_file = Path(tmp) / "real.txt"
            link_file = Path(tmp) / "link.txt"
            real_file.write_bytes("A\u200bB\r\nC\r\n".encode("utf-8"))
            link_file.symlink_to(real_file)

            res = self._run(["--in-place", str(link_file)])
            self.assertEqual(res.returncode, 0)
            self.assertTrue(link_file.is_symlink())
            self.assertEqual(real_file.read_bytes(), b"AB\r\nC\r\n")

    def test_invalid_utf8_exits_2(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad.bin"
            bad.write_bytes(b"\xff\xfe\x00")
            res = self._run(["--check", str(bad)])
            self.assertEqual(res.returncode, 2)

    def test_invalid_flag_combinations(self) -> None:
        res = self._run(["--in-place"])
        self.assertEqual(res.returncode, 2)
        res2 = self._run(["--in-place", "--check", "foo.txt"])
        self.assertEqual(res2.returncode, 2)


if __name__ == "__main__":
    unittest.main()
