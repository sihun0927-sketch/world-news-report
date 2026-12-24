"""별칭 후보: 날짜별 페이지에 나온 티어표 매체의 표기를 모아, 티어표에 없는 표기를 알려 준다."""

import argparse
import html
import re
import sys
from pathlib import Path
from typing import NamedTuple

from tools.selection import Outlet, _key, load_tiers

ROOT = Path(__file__).resolve().parent.parent
PAGE_NAME = re.compile(r"\d{4}-\d{2}-\d{2}\.html")

# 티어표의 매체마다, 그 매체를 가리킬 만한 표기를 느슨하게 잡는 패턴.
# 약어는 대소문자를 가린다(`30 ft` 같은 말을 피한다).
PATTERNS = {
    "BBC": r"(?i:bbc(?:\s+news|\s*뉴스)?)",
    "The Guardian": r"(?i:(?:the\s+)?guardian)|가디언",
    "Financial Times": r"(?i:financial\s*times)|파이낸셜\s*타임[스즈]|FT",
    "Wall Street Journal": r"(?i:(?:the\s+)?wall\s*street\s*journal)|월\s*스트리트\s*저널|WSJ",
    "New York Times": r"(?i:(?:the\s+)?new\s*york\s*times)|뉴욕\s*타임[스즈]|NYT",
    "NPR": r"NPR",
    "Deutsche Welle": r"(?i:deutsche\s*welle)|도이체\s*벨레|DW",
    "France24": r"(?i:france\s*24)|프랑스\s*24",
    "Al Jazeera": r"(?:(?i:al)|알)[\s-]*(?:(?i:jazeera)|자지라)",
    "Google News": r"(?i:google\s*news)|구글\s*뉴스",
}

_MARKUP = re.compile(r"(?is)<(style|script)\b.*?</\1>|<[^>]*>")


class Spelling(NamedTuple):
    """한 매체의 표기 하나와, 그 표기가 나온 리포트 날짜."""

    outlet: str
    spelling: str
    dates: list[str]
    listed: bool


def find_spellings(pages: dict[str, str], tiers: dict[str, Outlet]) -> list[Spelling]:
    """날짜별 페이지(리포트 날짜 → HTML)에서 매체 표기를 찾는다. 대소문자만 다른 표기는 하나로 센다."""
    found: dict[tuple[str, str], tuple[str, list[str]]] = {}
    for date in sorted(pages):
        text = html.unescape(_MARKUP.sub(" ", pages[date]))
        for outlet, pattern in PATTERNS.items():
            for match in re.finditer(rf"(?<![A-Za-z])(?:{pattern})(?![A-Za-z])", text):
                spelling = " ".join(match.group().split())
                dates = found.setdefault((outlet, _key(spelling)), (spelling, []))[1]
                if date not in dates:
                    dates.append(date)
    return [
        Spelling(outlet, spelling, dates, tiers.get(key, Outlet("", 0)).name == outlet)
        for (outlet, key), (spelling, dates) in found.items()
    ]


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="python -m tools.aliases",
        description="날짜별 페이지에 나온 매체 표기 가운데 티어표에 없는 것을 출력한다.",
    )
    parser.add_argument("--all", action="store_true", help="티어표에 있는 표기도 함께 출력한다")
    args = parser.parse_args()
    pages = {
        path.stem: path.read_text(encoding="utf-8")
        for path in ROOT.glob("*.html")
        if PAGE_NAME.fullmatch(path.name)
    }
    spellings = find_spellings(pages, load_tiers())
    # 콘솔 인코딩(Windows는 cp949)과 무관하게 UTF-8로 낸다.
    sys.stdout.reconfigure(encoding="utf-8")
    for s in sorted(spellings, key=lambda s: (s.outlet, -len(s.dates), s.spelling)):
        if args.all or not s.listed:
            mark = "표 안" if s.listed else "표 밖"
            print(f"{s.outlet}\t{s.spelling}\t{mark}\t{len(s.dates)}건\t{s.dates[0]}~{s.dates[-1]}")
    print(f"날짜별 페이지 {len(pages)}개, 표 밖 표기 {sum(not s.listed for s in spellings)}개")


if __name__ == "__main__":
    main()
