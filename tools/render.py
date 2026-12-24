"""렌더: 리포트 기록에서 날짜별 페이지를 만든다."""

from datetime import date
from html import escape

from tools.selection import Outlet, distinct_outlets

# 홈 화면 앱용 머리말
APP_HEAD = """\
<link rel="manifest" href="manifest.json">
<meta name="theme-color" content="#1A5376">
<link rel="apple-touch-icon" href="apple-touch-icon.png">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="apple-mobile-web-app-title" content="세계뉴스">
"""

STYLE = """\
<style>
  :root { --accent:#1A5376; }
  body { font-family:-apple-system,"Segoe UI","Malgun Gothic",sans-serif;
         max-width:720px; margin:0 auto; padding:2rem 1.2rem 4rem; color:#1a1a1a; line-height:1.75; }
  header h1 { font-size:1.5rem; margin:0 0 .3rem; }
  .meta { color:#888; font-size:.85rem; margin-bottom:2rem;
          border-bottom:2px solid var(--accent); padding-bottom:.8rem; }
  article { margin:0 0 1.8rem; }
  article h2 { font-size:1.15rem; color:var(--accent); margin:0 0 .4rem; line-height:1.45; }
  article p { margin:0; text-align:justify; }
  .sectors { margin-top:2.5rem; border-top:2px solid var(--accent); padding-top:1.2rem; }
  .sectors h2 { font-size:1.25rem; }
  .sector { margin:0 0 1rem; }
  .sector b { color:var(--accent); }
  footer { margin-top:3rem; color:#aaa; font-size:.8rem; }
</style>
"""

FOOTER = "세계 뉴스 리포트 · 자동 생성"


def korean_date(iso: str) -> str:
    """`"2026-12-24"` → `"2026년 12월 24일"`."""
    day = date.fromisoformat(iso)
    return f"{day.year}년 {day.month}월 {day.day}일"


def render_page(record: dict, tiers: dict[str, Outlet]) -> str:
    """검증을 통과하고 `date`가 있는 기록의 날짜별 페이지."""
    title = f"세계 뉴스 리포트 — {korean_date(record['date'])}"
    if "legacy" in record:
        meta, footer = record["legacy"]["meta"], record["legacy"]["footer"]
    else:
        meta, footer = _meta(record, tiers), FOOTER
    topics = "".join(map(_topic, record["topics"]))
    sectors = "".join(map(_sector, record["sectors"]))
    return f"""\
<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
{APP_HEAD}{STYLE}</head>
<body>
<header>
  <h1>{title}</h1>
  <div class="meta">{escape(meta)}</div>
</header>
<section class="news">
{topics}</section>
<div class="sectors">
  <h2>오늘 주목 섹터</h2>
{sectors}</div>
<footer>{escape(footer)}</footer>
</body>
</html>
"""


def _meta(record, tiers):
    sources = [source for topic in record["topics"] for source in topic["sources"]]
    outlets = len(distinct_outlets(sources, tiers))
    parts = [f"수집 매체 {outlets}곳", f"주요 토픽 {len(record['topics'])}건", "최근 24시간 기준"]
    if "note" in record:
        parts.append(record["note"])
    return " · ".join(parts)


def _topic(topic):
    return f"""\
  <article>
    <h2>{escape(topic["headline"])}</h2>
    <p>{escape(topic["summary"])}</p>
  </article>
"""


def _sector(sector):
    return f"""\
  <div class="sector">
    <b>{escape(sector["name"])}</b>
    <p>{escape(sector["reason"])}</p>
  </div>
"""
