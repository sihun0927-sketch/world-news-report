import json
import unittest
from html.parser import HTMLParser
from pathlib import Path

from tools.record import validate
from tools.render import render_page
from tools.selection import load_tiers

GOLDEN = Path(__file__).with_name("golden")


class GoldenTest(unittest.TestCase):
    """`golden/<이름>.json`을 렌더하면 `golden/<이름>.html`과 바이트까지 같다."""

    maxDiff = None

    def check(self, name, *, legacy=False):
        record = json.loads((GOLDEN / f"{name}.json").read_text(encoding="utf-8"))
        self.assertEqual(validate(record, legacy=legacy), [])
        expected = (GOLDEN / f"{name}.html").read_bytes().decode("utf-8")
        self.assertEqual(render_page(record, load_tiers()), expected)

    def test_legacy_record_renders_the_page_published_that_day(self):
        # 기준 파일은 렌더 결과가 아니라 2026-12-23에 발행된 페이지 그대로다.
        self.check("2026-12-23", legacy=True)

    def test_new_record_renders_counted_meta_line_and_common_footer(self):
        self.check("new-record")


def sample():
    """실행이 쓰는 칸과 날짜를 채운 기록."""
    return {
        "date": "2026-06-01",
        "topics": [
            topic("첫째 토픽", "BBC", "NPR"),
            topic("둘째 토픽", "NPR", "Reuters"),
        ],
        "sectors": [{"name": "해운", "reason": "보험료가 오른다."}],
    }


def topic(headline, *outlets):
    return {
        "headline": headline,
        "summary": f"{headline}의 요약.",
        "sources": [{"outlet": o, "url": f"https://example.com/{i}"} for i, o in enumerate(outlets)],
    }


def render(record):
    return render_page(record, load_tiers())


def shown_texts(page):
    """페이지에서 요소마다 보이는 글자."""
    texts = []

    class Reader(HTMLParser):
        def handle_data(self, data):
            texts.append(data)

    reader = Reader()
    reader.feed(page)
    reader.close()
    return texts


# 홈 화면 앱으로 열기 위한 6줄. 2026-12-23까지 발행된 페이지와 같다.
APP_HEAD = """
<link rel="manifest" href="manifest.json">
<meta name="theme-color" content="#1A5376">
<link rel="apple-touch-icon" href="apple-touch-icon.png">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="apple-mobile-web-app-title" content="세계뉴스">
"""


class RenderPageTest(unittest.TestCase):
    def test_title_and_heading_have_the_korean_date(self):
        page = render(sample())
        self.assertIn("<title>세계 뉴스 리포트 — 2026년 6월 1일</title>", page)
        self.assertIn("<h1>세계 뉴스 리포트 — 2026년 6월 1일</h1>", page)

    def test_head_has_the_home_screen_app_lines(self):
        self.assertIn(APP_HEAD, render(sample()).partition("</head>")[0])

    def test_meta_line_counts_outlets_and_topics(self):
        # BBC, NPR, Reuters. 두 토픽에 나온 NPR은 한 곳이다.
        self.assertIn(
            '<div class="meta">수집 매체 3곳 · 주요 토픽 2건 · 최근 24시간 기준</div>',
            render(sample()),
        )

    def test_meta_line_counts_outlets_the_way_the_score_does(self):
        cases = [
            ("같은 매체의 다른 표기", ["FT", "Financial Times", "파이낸셜타임스"], 1),
            ("대소문자·공백만 다른 표 밖 매체", ["Reuters", " reuters "], 1),
            ("서로 다른 표 밖 매체", ["Reuters", "CNN"], 2),
        ]
        for name, outlets, count in cases:
            with self.subTest(name):
                r = sample()
                # 표기가 서로 다른 토픽에 흩어져 있어도 한 곳이다.
                r["topics"] = [topic(f"토픽 {o}", o) for o in outlets]
                self.assertIn(f"수집 매체 {count}곳 · 주요 토픽 {len(outlets)}건", render(r))

    def test_meta_line_does_not_count_the_collection_record(self):
        # 닿은 매체는 2곳, 수집 기록 전체는 3곳이지만 출처에 나온 매체는 1곳이다.
        r = sample()
        r["topics"] = [topic("토픽", "BBC")]
        r["collection"] = [
            {"outlet": "BBC", "reached": True, "articles": 3, "error": None},
            {"outlet": "NPR", "reached": True, "articles": 2, "error": None},
            {"outlet": "DW", "reached": False, "articles": 0, "error": "접근 제한"},
        ]
        self.assertIn("수집 매체 1곳 · 주요 토픽 1건", render(r))

    def test_note_follows_the_meta_line(self):
        r = sample()
        r["note"] = "일부 매체에 닿지 못했다"
        self.assertIn(
            '<div class="meta">수집 매체 3곳 · 주요 토픽 2건 · 최근 24시간 기준 · 일부 매체에 닿지 못했다</div>',
            render(r),
        )

    def test_text_is_shown_literally(self):
        text = """P&G <b>"x"</b> 'y' &amp;"""
        # 브라우저처럼 읽었을 때, 넣은 글자가 태그로 바뀌지 않고 그 자리에 그대로 있어야 한다.
        r = sample()
        r["topics"] = [{**topic("", "BBC"), "headline": f"헤드라인 {text}", "summary": f"요약 {text}"}]
        r["sectors"] = [{"name": f"섹터 {text}", "reason": f"이유 {text}"}]
        r["note"] = f"메모 {text}"
        shown = shown_texts(render(r))
        for expected in (
            f"헤드라인 {text}",
            f"요약 {text}",
            f"섹터 {text}",
            f"이유 {text}",
            f"수집 매체 1곳 · 주요 토픽 1건 · 최근 24시간 기준 · 메모 {text}",
        ):
            with self.subTest(expected):
                self.assertIn(expected, shown)

    def test_legacy_meta_and_footer_are_shown_verbatim(self):
        r = sample()
        r["note"] = "메모"
        r["legacy"] = {
            "meta": "수집 매체 약 9곳(Stars & Stripes · L'Orient Today) · 주요 토픽 7건",
            "footer": "세계 뉴스 자동 리포트 · KST 07:00 기준. 출처: White & Case, AT&amp;T <b>등</b>.",
        }
        shown = shown_texts(render(r))
        self.assertIn(r["legacy"]["meta"], shown)
        self.assertIn(r["legacy"]["footer"], shown)


if __name__ == "__main__":
    unittest.main()
