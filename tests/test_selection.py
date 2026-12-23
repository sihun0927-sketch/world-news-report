import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tools.selection import load_tiers, score, select_topics

ROOT = Path(__file__).resolve().parent.parent


def sources(*outlets):
    return [
        {"outlet": outlet, "url": f"https://example.com/{i}"}
        for i, outlet in enumerate(outlets)
    ]


class ScoreTest(unittest.TestCase):
    def test_score_cases(self):
        cases = [
            ("같은 매체 2건", ["BBC", "BBC"], 3),
            ("표 밖 매체", ["CNN"], 1),
            ("1+2티어", ["BBC", "NPR"], 5),
            ("대소문자·공백", [" bbc "], 3),
            ("표기만 다른 같은 매체", ["BBC", " bbc "], 3),
            ("표기만 다른 표 밖 매체", ["CNN", "cnn "], 1),
            ("서로 다른 표 밖 매체", ["CNN", "Reuters"], 2),
            ("같은 매체의 다른 표기", ["FT", "Financial Times", "파이낸셜타임스"], 3),
            ("Guardian 표기", ["Guardian", "The Guardian"], 3),
            ("WSJ 표기", ["WSJ", "Wall Street Journal", "The Wall Street Journal", "월스트리트저널"], 3),
            ("NYT 표기", ["NYT", "New York Times", "The New York Times", "뉴욕타임스"], 3),
            ("DW 표기", ["DW", "Deutsche Welle"], 2),
            ("France24 표기", ["France24", "France 24", "프랑스24"], 2),
            ("Al Jazeera 표기", ["Al Jazeera", "알자지라", "알 자지라", "Al자지라"], 2),
            ("별칭의 대소문자·공백", [" ft ", "FINANCIAL TIMES"], 3),
            ("별칭으로 모은 뒤 다른 매체와 합산", ["FT", "Financial Times", "NPR", "CNN"], 6),
            ("출처 없음", [], 0),
        ]
        for name, outlets, expected in cases:
            with self.subTest(name):
                self.assertEqual(score(sources(*outlets), load_tiers()), expected)

    def test_every_listed_outlet_name_has_its_tier(self):
        by_points = {
            3: [
                "BBC", "The Guardian", "Guardian", "Financial Times", "FT", "파이낸셜타임스",
                "Wall Street Journal", "WSJ", "The Wall Street Journal", "월스트리트저널",
                "New York Times", "NYT", "The New York Times", "뉴욕타임스",
            ],
            2: [
                "NPR", "Deutsche Welle", "DW", "France24", "France 24", "프랑스24",
                "Al Jazeera", "알자지라", "알 자지라", "Al자지라",
            ],
            1: ["Google News"],
        }
        for points, outlets in by_points.items():
            for outlet in outlets:
                with self.subTest(outlet):
                    self.assertEqual(score(sources(outlet), load_tiers()), points)


class LoadTiersTest(unittest.TestCase):
    def load(self, *entries):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "tiers.json"
            path.write_text(json.dumps(entries, ensure_ascii=False), encoding="utf-8")
            return load_tiers(path)

    def test_name_shared_by_two_outlets_is_an_error(self):
        cases = [
            ("별칭과 별칭", ["Financial Times", "FT"], ["Free Times", "FT"], "ft"),
            ("대소문자·공백만 다른 별칭", ["Financial Times", "FT"], ["Free Times", " ft "], "ft"),
            ("별칭과 매체 이름", ["Financial Times", "FT"], ["FT"], "ft"),
            ("점수까지 같은 같은 이름", ["BBC"], ["BBC"], "bbc"),
            ("여럿 겹치면 먼저 적힌 이름", ["Financial Times", "FT"], ["Financial Times", "FT"], "financial times"),
        ]
        for case, first, second, shared in cases:
            with self.subTest(case):
                entries = [
                    {"name": name, "points": 3, "aliases": aliases}
                    for name, *aliases in (first, second)
                ]
                with self.assertRaises(ValueError) as caught:
                    self.load(*entries)
                for expected in (repr(shared), first[0], second[0]):
                    self.assertIn(expected, str(caught.exception))

    def test_name_repeated_within_one_outlet_is_allowed(self):
        tiers = self.load({"name": "BBC", "points": 3, "aliases": ["bbc"]})
        self.assertEqual(score(sources("BBC", "bbc"), tiers), 3)


# 점수마다 그 점수가 나오는 매체 구성 하나
OUTLETS_FOR = {
    0: [],
    1: ["CNN"],
    2: ["NPR"],
    3: ["BBC"],
    4: ["BBC", "CNN"],
    5: ["BBC", "NPR"],
    6: ["BBC", "The Guardian"],
}


def candidates(*points):
    """점수를 나열하면 "입력 순번:점수"를 헤드라인으로 단 토픽 목록을 만든다."""
    return [
        {"headline": f"{i}:{p}", "sources": sources(*OUTLETS_FOR[p])}
        for i, p in enumerate(points, start=1)
    ]


class SelectTopicsTest(unittest.TestCase):
    CASES = [
        ("2점 미만 제외", [5, 2, 2, 1], ["1:5", "2:2", "3:2"]),
        ("점수 내림차순", [2, 5, 3], ["2:5", "3:3", "1:2"]),
        (
            "최대 10건",
            [2, 2, 3, 3, 4, 4, 5, 5, 6, 6, 3, 2],
            ["9:6", "10:6", "7:5", "8:5", "5:4", "6:4", "3:3", "4:3", "11:3", "1:2"],
        ),
        ("보충", [3, 1, 1, 1], ["1:3", "2:1", "3:1"]),
        ("보충한 토픽은 뒤에 온다", [1, 1, 3, 1], ["3:3", "1:1", "2:1"]),
        ("2점 이상이 2건이면 1건만 보충", [1, 2, 1, 3], ["4:3", "2:2", "1:1"]),
        ("2점 이상이 없으면 1점으로 3건", [1, 1, 1, 1], ["1:1", "2:1", "3:1"]),
        ("보충할 토픽이 모자람", [3, 1], ["1:3", "2:1"]),
        ("보충 없음", [3, 2, 2, 1], ["1:3", "2:2", "3:2"]),
        ("동점은 입력 순서", [3, 5, 3, 5, 3], ["2:5", "4:5", "1:3", "3:3", "5:3"]),
        ("출처 없는 토픽은 보충에도 안 쓴다", [0, 3, 0], ["2:3"]),
        ("후보 없음", [], []),
    ]

    def test_selection_cases(self):
        for name, points, expected in self.CASES:
            with self.subTest(name):
                selected = select_topics(candidates(*points), load_tiers())
                self.assertEqual([t["headline"] for t in selected], expected)

    def test_aliases_are_merged_before_ranking(self):
        topics = [
            {"headline": "FT 두 표기", "sources": sources("FT", "Financial Times")},
            {"headline": "BBC와 NPR", "sources": sources("BBC", "NPR")},
        ]
        self.assertEqual(
            [(t["headline"], t["score"]) for t in select_topics(topics, load_tiers())],
            [("BBC와 NPR", 5), ("FT 두 표기", 3)],
        )

    def test_reapplying_to_the_result_changes_nothing(self):
        for name, points, _ in self.CASES:
            with self.subTest(name):
                once = select_topics(candidates(*points), load_tiers())
                self.assertEqual(select_topics(once, load_tiers()), once)

    def test_score_is_computed_and_other_fields_are_kept(self):
        topic = {"headline": "정상회담", "sources": sources("BBC", "NPR"), "score": 99}
        self.assertEqual(
            select_topics([topic], load_tiers()),
            [{"headline": "정상회담", "sources": sources("BBC", "NPR"), "score": 5}],
        )
        self.assertEqual(topic["score"], 99)


class CommandTest(unittest.TestCase):
    def test_prints_the_selected_topics_as_utf8_json(self):
        topics = [
            {"headline": "1점 — 제외", "sources": sources("CNN")},
            {"headline": "2점", "sources": sources("NPR")},
            {"headline": "3점", "sources": sources("BBC")},
            {"headline": "5점 — 첫째", "sources": sources("BBC", "NPR")},
        ]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "candidates.json"
            path.write_text(json.dumps(topics, ensure_ascii=False), encoding="utf-8")
            done = subprocess.run(
                [sys.executable, "-m", "tools.selection", str(path)],
                cwd=ROOT,
                capture_output=True,
            )
        self.assertEqual(done.returncode, 0, done.stderr)
        output = done.stdout.decode("utf-8")
        self.assertIn("5점 — 첫째", output)
        self.assertEqual(
            [(t["headline"], t["score"]) for t in json.loads(output)],
            [("5점 — 첫째", 5), ("3점", 3), ("2점", 2)],
        )


if __name__ == "__main__":
    unittest.main()
