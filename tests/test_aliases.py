import json
import unittest
from pathlib import Path

from tools.aliases import PATTERNS, find_spellings
from tools.selection import TIERS_PATH, load_tiers


def page(body):
    return f"<html><head><style>.bbc {{ color: red; }}</style></head><body>{body}</body></html>"


class FindSpellingsTest(unittest.TestCase):
    def setUp(self):
        self.tiers = load_tiers()

    def find(self, pages):
        return {
            (s.outlet, s.spelling): s
            for s in find_spellings({d: page(b) for d, b in pages.items()}, self.tiers)
        }

    def test_unlisted_spelling_is_reported_with_its_dates(self):
        found = self.find({
            "2026-01-02": "<p>Al-Jazeera가 보도했다.</p>",
            "2026-01-01": "<p>Al-Jazeera에 따르면, 그리고 다시 Al-Jazeera는</p>",
            "2026-01-03": "<p>알자지라는 전했다.</p>",
        })
        unlisted = found[("Al Jazeera", "Al-Jazeera")]
        self.assertFalse(unlisted.listed)
        self.assertEqual(unlisted.dates, ["2026-01-01", "2026-01-02"])
        self.assertTrue(found[("Al Jazeera", "알자지라")].listed)

    def test_spellings_that_differ_only_by_case_are_one(self):
        found = self.find({"2026-01-01": "<p>BBC</p>", "2026-01-02": "<p>bbc</p>"})
        self.assertEqual(list(found), [("BBC", "BBC")])
        self.assertEqual(found[("BBC", "BBC")].dates, ["2026-01-01", "2026-01-02"])

    def test_whitespace_runs_inside_a_spelling_are_one_space(self):
        found = self.find({"2026-01-01": "<p>뉴욕\n   타임스는</p>"})
        self.assertFalse(found[("New York Times", "뉴욕 타임스")].listed)

    def test_longer_spelling_wins_over_the_name_inside_it(self):
        found = self.find({"2026-01-01": "<p>BBC News와 The Guardian</p>"})
        self.assertEqual(set(found), {("BBC", "BBC News"), ("The Guardian", "The Guardian")})

    def test_markup_and_longer_words_are_ignored(self):
        found = self.find({
            "2026-01-01": '<p class="ft">SOFTWARE와 DWARF, NYTimes, NPRs는 매체가 아니다.</p>',
        })
        self.assertEqual(found, {})

    def test_abbreviation_followed_by_korean_is_found(self):
        found = self.find({"2026-01-01": "<p>FT는 전했고 WSJ도 보도했다.</p>"})
        self.assertEqual(
            set(found), {("Financial Times", "FT"), ("Wall Street Journal", "WSJ")}
        )


class PatternsTest(unittest.TestCase):
    def test_every_outlet_in_the_tier_table_has_a_pattern(self):
        names = [entry["name"] for entry in json.loads(Path(TIERS_PATH).read_text(encoding="utf-8"))]
        self.assertEqual(sorted(PATTERNS), sorted(names))

    def test_every_name_and_alias_in_the_tier_table_matches_its_own_pattern(self):
        tiers = load_tiers()
        for entry in json.loads(Path(TIERS_PATH).read_text(encoding="utf-8")):
            for name in [entry["name"], *entry["aliases"]]:
                with self.subTest(name=name):
                    found = find_spellings({"2026-01-01": f"<p>{name}</p>"}, tiers)
                    self.assertEqual(
                        [(s.outlet, s.spelling, s.listed) for s in found],
                        [(entry["name"], name, True)],
                    )


if __name__ == "__main__":
    unittest.main()
