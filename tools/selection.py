"""토픽 선정: 토픽 점수를 계산하고 실릴 토픽과 순서를 정한다."""

import argparse
import json
import sys
from pathlib import Path
from typing import NamedTuple

UNLISTED_POINTS = 1
MIN_CANDIDATE_POINTS = 2
FILLER_POINTS = 1
MAX_TOPICS = 10
MIN_TOPICS = 3
TIERS_PATH = Path(__file__).with_name("tiers.json")


class Outlet(NamedTuple):
    """티어표의 매체 하나."""

    name: str
    points: int


def load_tiers(path: Path = TIERS_PATH) -> dict[str, Outlet]:
    """티어표(소문자 매체 이름과 별칭 → 매체)를 읽는다. 한 이름이 두 매체에 속하면 ValueError."""
    tiers = {}
    for entry in json.loads(path.read_text(encoding="utf-8")):
        outlet = Outlet(entry["name"], entry["points"])
        for name in dict.fromkeys(map(_key, [entry["name"], *entry["aliases"]])):
            if name in tiers:
                raise ValueError(
                    f"티어표: {name!r}이(가) 두 매체에 속함: {tiers[name].name}, {outlet.name}"
                )
            tiers[name] = outlet
    return tiers


def score(sources: list[dict], tiers: dict[str, Outlet]) -> int:
    """서로 다른 매체의 티어 점수 합."""
    return sum(outlet.points for outlet in distinct_outlets(sources, tiers))


def distinct_outlets(sources: list[dict], tiers: dict[str, Outlet]) -> set[Outlet]:
    """출처에 나온 서로 다른 매체. 별칭은 한 매체로 모으고, 이름의 대소문자와 앞뒤 공백은 무시한다."""
    names = {_key(source["outlet"]) for source in sources}
    return {tiers.get(name, Outlet(name, UNLISTED_POINTS)) for name in names}


def _key(name: str) -> str:
    return name.strip().lower()


def select_topics(candidates: list[dict], tiers: dict[str, Outlet]) -> list[dict]:
    """실릴 토픽을 순서대로 돌려준다. 토픽마다 계산한 `score`가 들어간다."""
    scored = [{**topic, "score": score(topic["sources"], tiers)} for topic in candidates]
    # sorted는 안정 정렬이라 동점은 입력 순서를 유지한다.
    ranked = sorted(scored, key=lambda topic: topic["score"], reverse=True)
    selected = [topic for topic in ranked if topic["score"] >= MIN_CANDIDATE_POINTS][:MAX_TOPICS]
    if len(selected) < MIN_TOPICS:
        fillers = [topic for topic in ranked if topic["score"] == FILLER_POINTS]
        selected += fillers[: MIN_TOPICS - len(selected)]
    return selected


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="python -m tools.selection",
        description="실릴 토픽을 순서대로 JSON으로 출력한다.",
    )
    parser.add_argument("candidates", help="토픽 목록 JSON 파일(토픽마다 sources)")
    args = parser.parse_args()
    candidates = json.loads(Path(args.candidates).read_text(encoding="utf-8"))
    # 콘솔 인코딩(Windows는 cp949)과 무관하게 UTF-8로 낸다.
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(select_topics(candidates, load_tiers()), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
