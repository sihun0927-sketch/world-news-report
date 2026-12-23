import unittest

from tools.record import validate


def sample():
    """실행이 쓰는 칸을 모두 채운 올바른 기록."""
    return {
        "topics": [
            {
                "headline": "호르무즈 해협 선박 피격 확산",
                "summary": "유조선과 벌크선이 잇따라 피격됐다.",
                "sources": [
                    {"outlet": "BBC", "url": "https://www.bbc.com/news/1"},
                    {"outlet": "NPR", "url": "http://www.npr.org/2"},
                ],
            },
            {
                "headline": "크리스마스 휴전 앞두고 공습 지속",
                "summary": "세 차례 48시간 휴전이 예정돼 있다.",
                "sources": [{"outlet": "Al Jazeera", "url": "https://www.aljazeera.com/3"}],
            },
        ],
        "sectors": [{"name": "해운·해상보험", "reason": "전쟁보험료 부담이 커지고 있다."}],
        "note": "일부 매체에 닿지 못했다",
        "collection": [
            {"outlet": "BBC", "reached": True, "articles": 12, "error": None},
            {"outlet": "DW", "reached": False, "articles": 0, "error": "접근 제한"},
        ],
    }


class ValidateTest(unittest.TestCase):
    def test_valid_record_has_no_problems(self):
        self.assertEqual(validate(sample()), [])

    def test_optional_fields_may_be_absent(self):
        r = sample()
        del r["note"], r["collection"]
        self.assertEqual(validate(r), [])

    def test_zero_topics_rejected(self):
        r = sample()
        r["topics"] = []
        self.assertEqual(validate(r), ["topics: 1건 이상 10건 이하여야 함"])

    def test_ten_topics_accepted_eleven_rejected(self):
        r = sample()
        r["topics"] = r["topics"][:1] * 10
        self.assertEqual(validate(r), [])
        r["topics"] = r["topics"][:1] * 11
        self.assertEqual(validate(r), ["topics: 1건 이상 10건 이하여야 함"])

    def test_empty_summary_names_the_field(self):
        r = sample()
        r["topics"][0]["summary"] = " "
        self.assertEqual(validate(r), ["topics[0].summary: 비어 있음"])

    def test_every_blank_text_field_is_named(self):
        r = sample()
        r["topics"][1]["headline"] = ""
        r["topics"][0]["sources"][1]["outlet"] = "\t"
        r["sectors"][0]["name"] = ""
        r["sectors"][0]["reason"] = "\n"
        r["note"] = ""
        self.assertCountEqual(
            validate(r),
            [
                "topics[1].headline: 비어 있음",
                "topics[0].sources[1].outlet: 비어 있음",
                "sectors[0].name: 비어 있음",
                "sectors[0].reason: 비어 있음",
                "note: 비어 있음",
            ],
        )

    def test_missing_text_field_is_named(self):
        r = sample()
        del r["topics"][0]["headline"]
        self.assertEqual(validate(r), ["topics[0].headline: 비어 있음"])

    def test_non_string_text_field_is_named(self):
        r = sample()
        r["topics"][0]["summary"] = ["문단"]
        self.assertEqual(validate(r), ["topics[0].summary: 문자열이어야 함"])

    def test_non_http_source_url_rejected(self):
        for url in ("javascript:alert(1)", "ftp://bbc.com/1", "www.bbc.com/1", "https://", "http://[bbc"):
            with self.subTest(url=url):
                r = sample()
                r["topics"][0]["sources"][0]["url"] = url
                self.assertEqual(
                    validate(r), ["topics[0].sources[0].url: http(s) 주소가 아님"]
                )

    def test_blank_source_url_is_reported_once(self):
        r = sample()
        r["topics"][0]["sources"][0]["url"] = ""
        self.assertEqual(validate(r), ["topics[0].sources[0].url: 비어 있음"])

    def test_topic_needs_a_source_unless_legacy(self):
        r = sample()
        r["topics"][0]["sources"] = []
        self.assertEqual(validate(r), ["topics[0].sources: 1건 이상이어야 함"])
        self.assertEqual(validate(r, legacy=True), [])

    def test_legacy_sources_are_still_checked_when_present(self):
        r = sample()
        r["topics"][0]["sources"][0]["url"] = "javascript:alert(1)"
        self.assertEqual(
            validate(r, legacy=True),
            ["topics[0].sources[0].url: http(s) 주소가 아님"],
        )

    def test_no_sectors_rejected(self):
        r = sample()
        r["sectors"] = []
        self.assertEqual(validate(r), ["sectors: 1건 이상이어야 함"])

    def test_unknown_fields_rejected_at_every_level(self):
        r = sample()
        r["extra"] = 1
        r["topics"][0]["title"] = "x"
        r["topics"][0]["sources"][0]["name"] = "x"
        r["sectors"][0]["why"] = "x"
        r["collection"][0]["count"] = 1
        self.assertCountEqual(
            validate(r),
            [
                "extra: 알 수 없는 칸",
                "topics[0].title: 알 수 없는 칸",
                "topics[0].sources[0].name: 알 수 없는 칸",
                "sectors[0].why: 알 수 없는 칸",
                "collection[0].count: 알 수 없는 칸",
            ],
        )

    def test_fields_written_by_code_are_known(self):
        r = sample()
        r["date"] = "2026-12-24"
        r["topics"][0]["score"] = 5
        self.assertEqual(validate(r), [])

    def test_legacy_field_only_allowed_in_legacy_records(self):
        r = sample()
        r["legacy"] = {"meta": "수집 매체 약 3곳", "footer": "자동 생성"}
        self.assertEqual(validate(r, legacy=True), [])
        self.assertEqual(validate(r), ["legacy: 알 수 없는 칸"])

    def test_legacy_meta_and_footer_are_text(self):
        r = sample()
        r["legacy"] = {"meta": " ", "extra": 1}
        self.assertCountEqual(
            validate(r, legacy=True),
            [
                "legacy.meta: 비어 있음",
                "legacy.footer: 비어 있음",
                "legacy.extra: 알 수 없는 칸",
            ],
        )

    def test_note_must_be_one_line(self):
        for note in ("첫 줄\n둘째 줄", "첫 줄\r\n둘째 줄", "끝에 줄바꿈\n"):
            with self.subTest(note=note):
                r = sample()
                r["note"] = note
                self.assertEqual(validate(r), ["note: 한 줄이어야 함"])

    def test_collection_entry_shape(self):
        cases = [
            ("outlet", " ", "비어 있음"),
            ("outlet", 3, "문자열이어야 함"),
            ("reached", "yes", "true 또는 false여야 함"),
            ("reached", 1, "true 또는 false여야 함"),
            ("articles", -1, "0 이상의 정수여야 함"),
            ("articles", 1.5, "0 이상의 정수여야 함"),
            ("articles", "12", "0 이상의 정수여야 함"),
            ("articles", True, "0 이상의 정수여야 함"),
            ("error", 403, "문자열 또는 null이어야 함"),
            ("error", "", "비어 있음"),
        ]
        for field, value, message in cases:
            with self.subTest(field=field, value=value):
                r = sample()
                r["collection"][1][field] = value
                self.assertEqual(validate(r), [f"collection[1].{field}: {message}"])

    def test_collection_entry_needs_every_field(self):
        r = sample()
        r["collection"] = [{}]
        self.assertEqual(
            validate(r),
            [
                "collection[0].outlet: 비어 있음",
                "collection[0].reached: true 또는 false여야 함",
                "collection[0].articles: 0 이상의 정수여야 함",
                "collection[0].error: 문자열 또는 null이어야 함",
            ],
        )

    def test_missing_lists_are_reported_like_empty_ones(self):
        r = sample()
        del r["topics"][0]["sources"], r["sectors"]
        self.assertEqual(
            validate(r),
            ["topics[0].sources: 1건 이상이어야 함", "sectors: 1건 이상이어야 함"],
        )
        del r["topics"]
        self.assertIn("topics: 1건 이상 10건 이하여야 함", validate(r))

    def test_wrong_container_type_names_the_field(self):
        for field in ("topics", "sectors", "collection"):
            for value in ("x", {"a": 1}, None):
                with self.subTest(field=field, value=value):
                    r = sample()
                    r[field] = value
                    self.assertEqual(validate(r), [f"{field}: 목록이어야 함"])
        r = sample()
        r["topics"][0]["sources"] = "BBC"
        self.assertEqual(validate(r), ["topics[0].sources: 목록이어야 함"])

    def test_wrong_entry_type_names_the_entry(self):
        r = sample()
        r["topics"][0]["sources"][0] = "BBC"
        r["topics"][1] = "토픽"
        r["sectors"][0] = "섹터"
        r["collection"][1] = None
        r["legacy"] = "원문"
        self.assertEqual(
            validate(r, legacy=True),
            [
                "topics[0].sources[0]: 객체여야 함",
                "topics[1]: 객체여야 함",
                "sectors[0]: 객체여야 함",
                "collection[1]: 객체여야 함",
                "legacy: 객체여야 함",
            ],
        )
