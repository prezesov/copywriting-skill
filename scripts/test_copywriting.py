#!/usr/bin/env python3
"""Tests for copywriting.py. No network and no Claude: the engine is a stub."""

import contextlib
import io
import re
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import copywriting as c


def rules(text):
    return {f["rule"] for f in c.lint(text)}


def reply(*texts):
    queue = list(texts)
    return lambda prompt, model, effort, timeout: queue.pop(0)


class Lint(unittest.TestCase):
    def test_plain_text_is_clean(self):
        self.assertEqual(c.lint("Przepisaliśmy stronę cennika pod nowe pakiety. Trzy konta kosztują teraz 40 zł, "
                                "a umowę można rozwiązać z miesięcznym wyprzedzeniem.\n"), [])

    def test_phrases_and_line_numbers(self):
        hits = c.lint("Zwykłe zdanie.\nW dzisiejszym dynamicznym świecie to nie tylko dashboard.\n")
        self.assertEqual({h["line"] for h in hits}, {2})
        self.assertLessEqual({"dzisiejszy-swiat", "nie-tylko-ale"}, {h["rule"] for h in hits})

    def test_english(self):
        self.assertLessEqual({"puste-slownictwo", "zwrot-czatbota"}, rules("Unlock growth. I hope this helps!"))

    def test_structure(self):
        self.assertIn("staccato", rules("Zero szablonów. Zero ustawień. Zero ulg."))
        self.assertIn("anafora", rules("Działa bez sieci cały dzień. Działa na każdym telefonie. Działa w tle po cichu."))
        self.assertIn("etykieta-na-liscie", rules("- **A:** raz\n- **B:** dwa\n- **C:** trzy\n"))
        self.assertIn("krzyk", rules("Musimy DZIAŁAĆ TERAZ NATYCHMIAST."))
        self.assertIn("zdanie-na-linijke", rules("\n\n".join(["To jest zwykłe zdanie."] * 7)))

    def test_code_and_urls_ignored(self):
        self.assertEqual(c.lint("```\nseamless -- robust\n```\n`unlock` https://a.pl/seamless\n"), [])

    def test_catalog_bad_examples_are_mostly_detected(self):
        bad = re.findall(r"^- \*\*Źle:\*\* (.+)$", c.CATALOG.read_text(encoding="utf-8"), re.M)
        good = re.findall(r"^- \*\*Dobrze:\*\* (.+)$", c.CATALOG.read_text(encoding="utf-8"), re.M)
        caught, false = sum(bool(c.lint(b)) for b in bad), sum(bool(c.lint(g)) for g in good)
        print(f"\ncatalog: bad {caught}/{len(bad)}, good flagged {false}/{len(good)}")
        self.assertGreaterEqual(caught / len(bad), 0.6)
        self.assertLessEqual(false / len(good), 0.05)


class Facts(unittest.TestCase):
    def test_missing_and_added(self):
        self.assertEqual(c.fact_problems("Cena 49,99 zł.", "Cena 49,99."), [])
        self.assertEqual(c.fact_problems("Mamy 3 biura, x@y.pl", "Mamy 4 biura"), ["brakuje: 3, x@y.pl", "dodano: 4"])
        self.assertTrue(c.fact_problems("Opinia: [UZUPEŁNIJ: klient]", "Opinia."))
        self.assertEqual(c.fact_problems("Adres https://a.pl/x.", "**https://a.pl/x**"), [])

    def test_signs_thousands_and_repeats(self):
        self.assertTrue(c.fact_problems("Temperatura -5 stopni", "Temperatura 5 stopni"))
        self.assertTrue(c.fact_problems("Cena 1 200 zł", "Cena 200 zł plus 1 zł"))
        self.assertTrue(c.fact_problems("Budżet 10 zł, koszt 10 zł", "Budżet 10 zł"))
        self.assertEqual(c.fact_problems("Cena 1 200 zł, 2-3 dni", "W 2-3 dni za 1200 zł"), [])

    def test_urls_kept_exactly(self):
        self.assertTrue(c.fact_problems("https://example.com/a_(b)", "https://example.com/a_(b"))
        self.assertEqual(c.fact_problems("(https://example.com/a_(b))", "https://example.com/a_(b)."), [])
        url = "https://example.com/a\u2013b"
        self.assertEqual(c.clean_text(f"Tu \u2013 {url}")[0], f"Tu - {url}")
        self.assertEqual(c.humanize(f"Zobacz {url}", engine=reply(f"Zobacz: {url}")), f"Zobacz: {url}\n")

    def test_long_input_is_fast(self):
        for chunk in ("a", "a.", "1 ", "1", "word ", "A ", "ala - ", "! ", "https://a.pl/x) ", "- **a** b\n", "nie tylko "):
            text = (chunk * c.MAX_BYTES)[:c.MAX_BYTES]
            start = time.monotonic()
            c.facts(text), c.lint(text), c.clean_text(text)
            self.assertLess(time.monotonic() - start, 5, chunk)


class Humanize(unittest.TestCase):
    def test_retry_then_success(self):
        self.assertEqual(c.humanize("Mamy 3 biura.", engine=reply("Mamy biura.", "Biura są 3.")), "Biura są 3.\n")

    def test_blocks_changed_facts(self):
        with self.assertRaises(c.ToolError) as e:
            c.humanize("Mamy 3 biura.", engine=reply("Mamy 4.", "Mamy 5."))
        self.assertEqual(e.exception.code, 4)

    def test_attempts_share_one_time_limit(self):
        seen = []

        def engine(prompt, model, effort, timeout):
            seen.append(timeout)
            time.sleep(0.02)
            return "Mamy 4."
        with self.assertRaises(c.ToolError):
            c.humanize("Mamy 3.", engine=engine)
        self.assertLess(seen[1], seen[0])
        self.assertLessEqual(seen[0], c.TIMEOUT_S)

    def test_output_cleaned_and_unfenced(self):
        self.assertEqual(c.humanize("Ala ma kota", engine=reply("```\nAla\u200b \u2014 kot\n```")), "Ala - kot\n")

    def test_prompt_joins_all_parts(self):
        p = c.build_prompt("TRESC", "PROBKA", c.lint("Unlock"), "")
        for part in ("TRESC", "PROBKA", "puste-slownictwo", "Humanizer: remove", "Katalog wzorców"):
            self.assertIn(part, p)


class Cli(unittest.TestCase):
    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            return c.main(list(args)), out.getvalue(), err.getvalue()

    def test_exit_codes(self):
        with tempfile.TemporaryDirectory() as d:
            src, out = Path(d, "in.txt"), Path(d, "out.txt")
            src.write_text("Mamy 3 biura.\n", encoding="utf-8")
            with mock.patch.object(c, "find_claude", side_effect=c.ToolError(3, "brak")):
                self.assertEqual(self.run_cli("run", str(src), "-o", str(out))[0], 3)
            self.assertFalse(out.exists())
            self.assertEqual(self.run_cli("run", str(src), "-o", str(src))[0], 2)
            self.assertEqual(self.run_cli("lint", str(Path(d, "nope")))[0], 2)
            self.assertEqual(self.run_cli("check", str(src), "--source", str(src))[0], 0)
            out.write_text("Mamy 4 biura.\n", encoding="utf-8")
            self.assertEqual(self.run_cli("check", str(out), "--source", str(src))[0], 4)
            out.write_text("Mamy\u200b biura.\n", encoding="utf-8")
            self.assertEqual(self.run_cli("check", str(out))[0], 1)


if __name__ == "__main__":
    unittest.main()
