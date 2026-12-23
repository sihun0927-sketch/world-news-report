"""리포트 기록의 형식 검증."""

from urllib.parse import urlsplit


def validate(record: dict, *, legacy: bool = False) -> list[str]:
    """기록의 문제를 `"topics[2].summary: 비어 있음"` 꼴로 한 줄씩 돌려준다. 빈 리스트면 통과.

    legacy는 과거에서 옮긴 기록이라는 뜻이다. 출처가 없어도 되고 `legacy` 칸을 가질 수 있다.
    `date`와 `score`는 코드가 써 넣는 칸이라 있어도 되지만 값은 보지 않는다.
    """
    known = {"date", "topics", "sectors", "note", "collection"}
    if legacy:
        known.add("legacy")
    problems = _unknown(record, known, "")

    topics = record.get("topics", [])
    if isinstance(topics, list) and not 1 <= len(topics) <= 10:
        problems.append("topics: 1건 이상 10건 이하여야 함")
    problems += _each(topics, "topics", lambda topic, path: _topic(topic, path, legacy))

    problems += _at_least_one(record.get("sectors", []), "sectors", _sector)
    if "note" in record:
        problems += _note(record["note"], "note")
    if "collection" in record:
        problems += _each(record["collection"], "collection", _collection_entry)
    if legacy and "legacy" in record:
        problems += _texts(record["legacy"], "legacy", ("meta", "footer"))
    return problems


def _topic(topic, path, legacy):
    if not isinstance(topic, dict):
        return [f"{path}: 객체여야 함"]
    problems = _unknown(topic, {"headline", "summary", "sources", "score"}, f"{path}.")
    problems += _text(topic.get("headline"), f"{path}.headline")
    problems += _text(topic.get("summary"), f"{path}.summary")
    check_list = _each if legacy else _at_least_one
    problems += check_list(topic.get("sources", []), f"{path}.sources", _source)
    return problems


def _source(source, path):
    if not isinstance(source, dict):
        return [f"{path}: 객체여야 함"]
    problems = _unknown(source, {"outlet", "url"}, f"{path}.")
    problems += _text(source.get("outlet"), f"{path}.outlet")
    problems += _url(source.get("url"), f"{path}.url")
    return problems


def _sector(sector, path):
    return _texts(sector, path, ("name", "reason"))


def _collection_entry(entry, path):
    if not isinstance(entry, dict):
        return [f"{path}: 객체여야 함"]
    problems = _unknown(entry, {"outlet", "reached", "articles", "error"}, f"{path}.")
    problems += _text(entry.get("outlet"), f"{path}.outlet")
    if not isinstance(entry.get("reached"), bool):
        problems.append(f"{path}.reached: true 또는 false여야 함")
    articles = entry.get("articles")
    # bool은 int의 하위 타입이라 따로 거른다.
    if not isinstance(articles, int) or isinstance(articles, bool) or articles < 0:
        problems.append(f"{path}.articles: 0 이상의 정수여야 함")
    if "error" not in entry or not isinstance(entry["error"], (str, type(None))):
        problems.append(f"{path}.error: 문자열 또는 null이어야 함")
    elif entry["error"] is not None:
        problems += _text(entry["error"], f"{path}.error")
    return problems


def _note(note, path):
    problems = _text(note, path)
    if not problems and note.splitlines() != [note]:
        problems.append(f"{path}: 한 줄이어야 함")
    return problems


def _texts(value, path, keys):
    """텍스트 칸만으로 된 객체."""
    if not isinstance(value, dict):
        return [f"{path}: 객체여야 함"]
    problems = _unknown(value, keys, f"{path}.")
    for key in keys:
        problems += _text(value.get(key), f"{path}.{key}")
    return problems


def _text(value, path):
    if value is not None and not isinstance(value, str):
        return [f"{path}: 문자열이어야 함"]
    if value is None or not value.strip():
        return [f"{path}: 비어 있음"]
    return []


def _url(value, path):
    problems = _text(value, path)
    if problems:
        return problems
    try:
        parts = urlsplit(value)
        valid = parts.scheme in ("http", "https") and bool(parts.netloc)
    except ValueError:
        valid = False
    return [] if valid else [f"{path}: http(s) 주소가 아님"]


def _at_least_one(value, path, check):
    if value == []:
        return [f"{path}: 1건 이상이어야 함"]
    return _each(value, path, check)


def _each(value, path, check):
    if not isinstance(value, list):
        return [f"{path}: 목록이어야 함"]
    return [p for i, item in enumerate(value) for p in check(item, f"{path}[{i}]")]


def _unknown(value, known, prefix):
    return [f"{prefix}{key}: 알 수 없는 칸" for key in value if key not in known]
