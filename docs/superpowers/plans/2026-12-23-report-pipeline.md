# 리포트 파이프라인(발행·렌더·선정·점검·레시피) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 실행이 리포트 기록(JSON) 하나를 쓰고 명령 하나를 부르면, 검증·렌더·발행이 저장소의 코드로 끝나게 한다.

**Architecture:** 실행(LLM)은 토픽 묶기와 요약만 하고, 점수 계산·날짜·HTML·git은 `tools/`의 Python module이 한다. 리포트 기록이 원본이고 날짜별 페이지·최신본·아카이브 목록은 기록에서 렌더한 파생물로 함께 커밋된다. GitHub Actions의 점검이 매일 결과를 독립적으로 확인한다.

**Tech Stack:** Python 3 표준 라이브러리만(`unittest`, `json`, `html`, `subprocess`, `datetime`), git, GitHub Actions.

**Spec:** GitHub 이슈 #1(spec)과 그 하위 이슈 #2~#17. 용어는 `GLOSSARY.md`, 빠진 날과 얇은 리포트의 결정은 `docs/adr/0001-missing-days-stay-missing-thin-reports-publish.md`를 따른다. Task 1~9는 이슈 #2~#17에 대응한다(Task 3 → #4·#5·#6, Task 4 → #7·#8·#9, Task 5 → #10·#11·#12, Task 6 → #13·#14).

## Global Constraints

- 의존성 설치 금지. 표준 라이브러리만 쓴다. 테스트 러너는 `python -m unittest discover -s tests`(클라우드에서는 `python3`).
- 모든 명령은 저장소 루트에서 `python -m tools.<이름>` 꼴로 부른다. `tools/`를 스크립트 경로로 직접 실행하지 않는다(표준 라이브러리 이름 가림 방지).
- 기록의 직렬화는 하나로 고정한다: `json.dumps(record, ensure_ascii=False, indent=2) + "\n"`, 키 순서는 `date, topics, sectors, note, collection, legacy`, 토픽 안은 `headline, summary, sources, score`. "내용이 같다"는 이 바이트의 일치를 뜻한다.
- 생성물(`*.html`, `reports/*.json`, `tests/golden/*`)의 줄바꿈은 LF이고 `.gitattributes`에서 `-text`로 변환을 끈다. 점검과 발행은 작업 트리가 아니라 git 객체(`origin/main` 또는 지정한 rev)를 읽는다.
- KST는 `datetime.timezone(datetime.timedelta(hours=9))` 고정 오프셋으로 계산한다. `zoneinfo`와 `TZ=Asia/Seoul date`는 이 PC에서 동작하지 않는다.
- 발행 한 번 = `origin/main`의 커밋 하나, 부모 하나. 바뀌는 경로는 `reports/YYYY-MM-DD.json`, `YYYY-MM-DD.html`, `index.html`, `archive.html` 넷뿐이다.
- 머지 커밋, 강제 푸시, 히스토리 재작성 금지. 푸시 거절 시 같은 기록으로 최대 3회 재시도.
- 거부나 실패 뒤 원격은 그대로다. 분리된 HEAD나 낡은 로컬 `main`에서 불러도 결과가 같다.
- 리포트 날짜는 발행 순간의 KST 날짜이며 module이 기록에 써 넣는다. 지난 날짜 발행은 없다.
- 그 날짜의 기록이 이미 있으면 발행 거부. 내용이 같으면 "이미 발행됨"으로 성공. `--replace`는 오늘 날짜에만 동작.
- `index.html`은 가장 최근 `YYYY-MM-DD.html`의 바이트 단위 사본이다.
- 커밋 메시지는 `YYYY-MM-DD 리포트`.
- `manifest.json`, `icon-192.png`, `icon-512.png`, `apple-touch-icon.png`, `.nojekyll`은 건드리지 않는다.
- 렌더 결과의 디자인은 `2026-12-23.html`과 같다(같은 `<style>`, 같은 PWA 머리말 6줄, `div.sectors` 골격). 추가되는 것은 출처 링크와 페이지 하단의 "이전 리포트"·"지난 리포트" 링크뿐이다. "다음 리포트" 링크는 없다.
- 티어 점수: 1티어 3점(BBC, The Guardian, Financial Times, Wall Street Journal, New York Times), 2티어 2점(NPR, Deutsche Welle, France24, Al Jazeera), 3티어 1점(Google News와 표에 없는 모든 매체).
- 선정 규칙: 같은 매체는 1회만 센다. 2점 이상만 후보. 점수 내림차순 최대 10건. 2점 이상이 3건 미만일 때만 1점 토픽으로 3건까지 보충.
- 얇은 리포트: 토픽 4건 이하 또는 1티어 매체에 닿은 곳 0. 발행은 하고 점검이 알린다.
- 예약 루틴의 프롬프트와 실행 환경은 이 계획의 어떤 task도 바꾸지 않는다. 교체는 Task 9에서 사람의 확인을 받은 뒤에만 한다.
- 작업은 `feat/report-pipeline` 브랜치에서 하고, `main`으로의 푸시와 PR은 사용자가 요청할 때만 한다.

## Review Focus

- 기록에 `<`, `&`, 따옴표가 들어간 헤드라인: 페이지에 글자 그대로 보여야 한다(Task 3).
- 출처 주소가 `javascript:` 등 http(s)가 아닌 값: 기록 검증에서 거부되어야 한다(Task 1).
- 재시도 중 원격에 같은 날짜의 기록이 이미 올라온 경우: 덮어쓰지 않고 거부해야 한다(Task 5).
- 작업 트리에 관계없는 수정 파일이 있는 상태에서 발행: 그 파일이 커밋에 섞이면 안 된다(Task 5).
- 23:59 KST에 시작해 자정을 넘긴 발행: 날짜는 발행 순간 한 번만 읽고 끝까지 같은 값을 써야 한다(Task 5).

---

## File Structure

| 경로 | 책임 |
|---|---|
| `tools/record.py` | 리포트 기록의 형식 검증 |
| `tools/tiers.json` | 티어표(매체마다 `name`, `points`, `aliases`를 가진 목록). 레시피가 이 파일을 가리킨다 |
| `tools/selection.py` | 토픽 점수 계산과 선정 규칙. CLI 겸용 |
| `.gitattributes` | 생성물의 줄바꿈 변환 끄기 |
| `tools/render.py` | 기록 → 날짜별 페이지 HTML, 기록 목록 → 아카이브 목록 HTML |
| `tools/publish.py` | 발행 명령. 검증·날짜 기입·렌더·커밋·푸시 |
| `tools/check.py` | 점검. 저장소 상태가 규칙에 맞는지 확인 |
| `tools/migrate.py` | 과거 204쪽을 기록으로 옮기는 일회성 스크립트 |
| `tests/` | `test_record.py`, `test_selection.py`, `test_render.py`, `test_publish.py`, `test_check.py`, `golden/` |
| `reports/YYYY-MM-DD.json` | 리포트 기록 |
| `archive.html` | 아카이브 목록 |
| `RECIPE.md` | 레시피 |
| `docs/routine-prompt-2026-06-01.md` | 교체 전 프롬프트 원문(되돌리기용) |
| `.github/workflows/check.yml` | 점검과 테스트 실행 |

### 리포트 기록의 형식

```json
{
  "date": "2026-12-24",
  "topics": [
    {
      "headline": "…",
      "summary": "…",
      "sources": [{"outlet": "BBC", "url": "https://…"}],
      "score": 5
    }
  ],
  "sectors": [{"name": "…", "reason": "…"}],
  "note": "…",
  "collection": [{"outlet": "BBC", "reached": true, "articles": 12, "error": null}],
  "legacy": {"meta": "…", "footer": "…"}
}
```

- 실행이 쓰는 칸: `topics[].headline/summary/sources`, `sectors`, `note`(선택), `collection`(선택).
- module이 쓰는 칸: `date`, `topics[].score`.
- `legacy`는 이전한 과거 기록에만 있다. 있으면 렌더가 메타 줄과 푸터를 원문 그대로 쓴다.

---

### Task 1: 기록 검증

**Files:**
- Create: `tools/record.py`, `tools/__init__.py`, `tests/__init__.py`, `tests/test_record.py`, `.gitattributes`(`reports/** -text`, `tests/golden/** -text`)

**Interfaces:**
- Produces: `validate(record: dict, *, legacy: bool = False) -> list[str]`. 문제마다 `"topics[2].summary: 비어 있음"` 꼴의 한 줄. 빈 리스트면 통과.

- [ ] **Step 1: 실패하는 테스트 작성** (`tests/test_record.py`)

```python
def test_valid_record_has_no_problems(self):
    self.assertEqual(validate(sample()), [])

def test_zero_topics_rejected(self):
    r = sample(); r["topics"] = []
    self.assertIn("topics: 1건 이상 10건 이하여야 함", validate(r))

def test_eleven_topics_rejected(self): ...          # 같은 메시지
def test_empty_summary_names_the_field(self):
    r = sample(); r["topics"][0]["summary"] = " "
    self.assertEqual(validate(r), ["topics[0].summary: 비어 있음"])

def test_non_http_source_url_rejected(self):
    r = sample(); r["topics"][0]["sources"][0]["url"] = "javascript:alert(1)"
    self.assertEqual(validate(r), ["topics[0].sources[0].url: http(s) 주소가 아님"])

def test_topic_needs_a_source_unless_legacy(self):
    r = sample(); r["topics"][0]["sources"] = []
    self.assertEqual(validate(r), ["topics[0].sources: 1건 이상이어야 함"])
    self.assertEqual(validate(r, legacy=True), [])

def test_no_sectors_rejected(self): ...             # "sectors: 1건 이상이어야 함"
def test_unknown_top_level_key_rejected(self): ...  # "extra: 알 수 없는 칸"
def test_note_must_be_one_line(self): ...           # 줄바꿈 포함 → "note: 한 줄이어야 함"
def test_collection_entry_shape(self): ...          # outlet 문자열, reached 불리언, articles 0 이상 정수, error 문자열 또는 null
```

- [ ] **Step 2: 실패 확인** — `python -m unittest tests.test_record -v`, `ImportError`로 실패.
- [ ] **Step 3: `validate` 구현.** 모든 텍스트 칸은 `str`이고 앞뒤 공백 제거 후 비어 있지 않아야 한다. `url`은 `urllib.parse.urlsplit`의 scheme이 `http`/`https`이고 netloc이 있어야 한다.
- [ ] **Step 4: 통과 확인** — 같은 명령, 전부 PASS.
- [ ] **Step 5: 커밋** — `git add tools tests && git commit -m "feat: 리포트 기록 검증"`

### Task 2: 토픽 선정

**Files:**
- Create: `tools/tiers.json`, `tools/selection.py`, `tests/test_selection.py`

**Interfaces:**
- Produces: `score(sources: list[dict], tiers: dict[str, Outlet]) -> int`, `select_topics(candidates: list[dict], tiers: dict[str, Outlet]) -> list[dict]`(각 토픽에 `score`를 넣어 실릴 순서대로 반환), `load_tiers() -> dict[str, Outlet]`. `Outlet(name, points)`는 티어표의 매체 하나이고, `load_tiers()`는 소문자 매체 이름과 별칭마다 그 매체의 `Outlet`을 준다.
- CLI: `python -m tools.selection candidates.json`은 선정된 토픽 목록을 JSON으로 stdout에 낸다. 실행은 이 결과에 있는 토픽만 요약한다.

- [ ] **Step 1: 실패하는 테스트 작성.** 사례 표 하나를 `subTest`로 돈다.

| 사례 | 입력(토픽별 매체) | 기대 |
|---|---|---|
| 같은 매체 2건 | [BBC, BBC] | 점수 3 |
| 표 밖 매체 | [CNN] | 점수 1 |
| 1+2티어 | [BBC, NPR] | 점수 5 |
| 대소문자·공백 | [" bbc "] | 점수 3 |
| 2점 미만 제외 | 5점, 2점, 2점, 1점 | 앞의 3건만 |
| 최대 10건 | 2점 이상 12건 | 점수 상위 10건 |
| 보충 | 3점, 1점, 1점, 1점 | 3점 + 1점 2건(입력 순) |
| 보충 없음 | 3점, 2점, 2점, 1점 | 1점 제외 |
| 동점 | 같은 점수 | 입력 순서 유지 |
| 출처 없음 | [] | 점수 0, 제외 |
| 다시 적용 | 선정 결과를 다시 입력 | 결과가 같다(멱등) |

- [ ] **Step 2: 실패 확인** — `python -m unittest tests.test_selection -v`
- [ ] **Step 3: 구현.** `tiers.json`은 매체마다 `name`, `points`, `aliases`를 적는 목록이다.

  ```json
  [
    {"name": "BBC", "points": 3, "aliases": []},
    {"name": "The Guardian", "points": 3, "aliases": ["Guardian"]},
    {"name": "Financial Times", "points": 3, "aliases": ["FT", "파이낸셜타임스"]},
    {"name": "Wall Street Journal", "points": 3, "aliases": ["The Wall Street Journal", "WSJ", "월스트리트저널"]},
    {"name": "New York Times", "points": 3, "aliases": ["The New York Times", "NYT", "뉴욕타임스"]},
    {"name": "NPR", "points": 2, "aliases": []},
    {"name": "Deutsche Welle", "points": 2, "aliases": ["DW"]},
    {"name": "France24", "points": 2, "aliases": ["France 24", "프랑스24"]},
    {"name": "Al Jazeera", "points": 2, "aliases": ["알자지라", "알 자지라", "Al자지라"]},
    {"name": "Google News", "points": 1, "aliases": []}
  ]
  ```

  `load_tiers()`는 매체 이름과 별칭을 `strip().lower()` 한 값마다 `Outlet(name, points)`를 주고, 한 이름이 두 매체에 속하면 `ValueError`를 낸다. `score`는 매체 이름을 같은 방식으로 조회해 별칭을 한 매체로 모은 뒤 점수를 더하고, 표에 없는 매체는 1점으로 센다.
- [ ] **Step 4: 통과 확인**
- [ ] **Step 5: 커밋** — `feat: 토픽 선정 규칙`

### Task 3: 렌더

**Files:**
- Create: `tools/render.py`, `tests/test_render.py`, `tests/golden/2026-12-23.html`, `tests/golden/with-sources.html`, `tests/golden/archive.html`

**Interfaces:**
- Consumes: 기록 형식(위 표).
- Produces: `render_page(record: dict, prev_date: str | None) -> str`, `render_archive(records: list[dict]) -> str`, `korean_date(iso: str) -> str`(`"2026-12-24"` → `"2026년 12월 24일"`).

- [ ] **Step 1: 실패하는 테스트 작성**

```python
def test_page_matches_golden(self): ...             # with-sources 기록 → golden 파일과 바이트 일치
def test_text_is_escaped(self):
    r = sample(); r["topics"][0]["headline"] = 'P&G <b>"x"</b>'
    self.assertIn("P&amp;G &lt;b&gt;&quot;x&quot;&lt;/b&gt;", render_page(r, None))
def test_title_and_h1_use_korean_date(self): ...    # "세계 뉴스 리포트 — 2026년 12월 24일" 두 곳
def test_meta_line_is_counted(self): ...            # "수집 매체 4곳 · 주요 토픽 3건 · 최근 24시간 기준", note가 있으면 " · " 뒤에 붙음
def test_legacy_meta_and_footer_are_verbatim(self): ...
def test_prev_link_present_and_absent(self): ...    # prev_date="2026-12-23" → href="2026-12-23.html", None이면 없음
def test_no_next_link(self): ...
def test_pwa_head_block_present(self): ...          # 프롬프트 원문의 6줄이 순서대로
def test_archive_lists_newest_first_with_first_headline(self): ...
```

- [ ] **Step 2: 실패 확인**
- [ ] **Step 3: 구현.** `<style>`과 `<head>`는 `2026-12-23.html`에서 그대로 옮긴 문자열 상수. 모든 텍스트는 `html.escape(s, quote=True)`. 매체 수는 `sources`의 서로 다른 `outlet` 수. 출처는 요약 `<p>` 뒤 `<p class="sources">`에 `<a href>` 나열. 푸터는 `세계 뉴스 리포트 · 자동 생성`과 링크 둘. `.sources`와 푸터 링크용 CSS 두 줄을 `<style>` 끝에 추가.
- [ ] **Step 4: golden 파일 생성과 눈 확인.** `2026-12-23.html`을 브라우저에서 원본과 나란히 열어 디자인이 같은지 본 뒤 golden으로 저장.
- [ ] **Step 5: 통과 확인 후 커밋** — `feat: 렌더 module`

### Task 4: 과거 204쪽 이전

**Files:**
- Create: `tools/migrate.py`, `reports/2026-06-01.json` … `reports/2026-12-23.json`
- Modify: `2026-*.html` 204개, `index.html`
- Create: `archive.html`

**Interfaces:**
- Consumes: `validate(record, legacy=True)`, `render_page`, `render_archive`.
- Produces: `extract(html_text: str, date: str) -> dict`(legacy 기록).

- [ ] **Step 1: 왕복 테스트 작성** (`tests/test_render.py`에 추가)

```python
def test_every_report_round_trips(self):
    # reports/*.json 각각: render_page 결과에서 extract로 다시 읽은
    # headline/summary/sector name/reason이 기록과 같다
```

- [ ] **Step 2: `extract` 구현.** 골격 3종(`section.sectors`+인라인 `— `, `section.sectors`+`<p>`, `div.sectors`+`<p>`)을 읽는다. 텍스트는 `html.unescape` 후 저장하되, 이스케이프되지 않은 `&`가 있던 7쪽은 그대로 `&`로 읽는다. `legacy.meta`와 `legacy.footer`는 원문.
- [ ] **Step 2b: 원문 보존 확인을 `migrate.py`에 넣는다.** 각 날짜에 대해 원래 페이지에서 태그를 걷어 낸 글자(공백 정규화)가 다시 렌더한 페이지의 헤드라인·요약·섹터·메타 줄·푸터 글자와 같은지 비교하고, 하나라도 다르면 아무것도 쓰지 않고 멈춘다. 새로 붙는 링크 문구만 예외다.
- [ ] **Step 3: 어긋난 19일의 차이 보고서 생성.** 19일(06-04, 06-05, 06-13, 06-16, 06-27, 07-18, 07-20, 07-24, 07-27, 07-28, 07-30, 08-06, 08-08, 08-30, 09-09, 09-26, 09-27, 09-28, 10-10)에 대해 날짜별 페이지와 그날 마지막 커밋의 `index.html`을 각각 `extract`해 토픽 단위 diff를 스크래치패드에 쓴다. **여기서 멈추고 사용자에게 보여 준 뒤 승인받는다.**
- [ ] **Step 4: 승인 후 이전 실행.** 19일은 그날의 `index.html`에서, 나머지는 날짜별 페이지에서 기록을 만든다. 204개 기록 저장 → 204쪽 다시 렌더 → `archive.html` 생성 → `index.html`을 `2026-12-23.html`의 사본으로. `.gitattributes`에 `*.html -text`를 추가한다.
- [ ] **Step 5: 확인** — 왕복 테스트 PASS, `python -m tools.check --today 2026-12-23` 문제 0건(Task 6 이후 재확인).
- [ ] **Step 6: 커밋** — `feat: 과거 204쪽을 리포트 기록으로 이전`. 이전 뒤에도 `migrate.py`는 저장소에 남긴다.

### Task 5: 발행

**Files:**
- Create: `tools/publish.py`, `tests/test_publish.py`, `tests/gitfixture.py`

**Interfaces:**
- Consumes: `validate`, `select_topics`, `load_tiers`, `render_page`, `render_archive`. `load_tiers()`는 매체 이름과 별칭(소문자)마다 `Outlet(name, points)`를 주고, 한 이름이 두 매체에 속하면 `ValueError`를 낸다(#22). 발행은 그 값을 `select_topics`에 그대로 넘긴다. 티어표를 읽다 난 `ValueError`는 기록을 고쳐 풀 수 없으므로 `rejected`가 아니라 `failed`로 끝낸다.
- Produces:
  - `publish(draft_path: str, repo: str, *, now: datetime | None = None, replace: bool = False, check_only: bool = False) -> Result`
  - `Result(kind: str, message: str)`, `kind`은 `"published" | "already" | "rejected" | "failed" | "checked"`.
  - CLI: `python -m tools.publish draft.json [--replace] [--check-only]`. 결과 한 줄을 stdout에 내고, `published`/`already`/`checked`는 종료 코드 0, `rejected`는 2, `failed`는 3.
- `tests/gitfixture.py`: `make_remote_and_clone(tmp) -> (remote_path, clone_path)`. bare 원격에 `index.html`, 기록 하나, 보호 파일들을 넣은 초기 커밋을 만든다.

- [ ] **Step 1: 실패하는 테스트 작성.** 전부 진짜 git, 임시 디렉터리.

```python
def test_publishes_one_commit_with_four_paths(self):
    # parents 1개, 변경 경로 == {reports/D.json, D.html, index.html, archive.html}
    # index.html 바이트 == D.html 바이트, 커밋 메시지 == "D 리포트"
def test_works_from_detached_head_with_stale_local_main(self): ...
def test_retries_after_rejected_push_without_merge(self):
    # 발행 도중 다른 클론이 원격에 무관한 커밋을 올림 → 결과 published, 머지 커밋 0
def test_same_date_rejected_and_identical_is_already(self): ...
def test_remote_gained_same_date_during_retry_is_rejected(self): ...
def test_invalid_record_rejected_and_remote_unchanged(self): ...
def test_score_is_recomputed_not_trusted(self):  # 초안의 score 값은 무시된다
def test_selection_is_reapplied(self):
    # 2점 이상 토픽 3건 + 1점 토픽 1건인 초안 → 발행된 기록에는 3건, 점수 내림차순
def test_now_is_read_once(self):
    # 호출마다 1분씩 가는 시계를 주입해도 기록·파일 이름·커밋 메시지의 날짜가 모두 같다
def test_date_is_stamped_from_now_in_kst(self):
    # now=2026-12-23T22:05Z → 기록의 date == "2026-12-24"
def test_replace_only_replaces_today(self): ...
def test_check_only_writes_nothing_remote(self): ...
def test_dirty_unrelated_file_is_not_committed(self): ...
def test_push_failure_three_times_is_failed_and_remote_unchanged(self): ...
```

- [ ] **Step 2: 실패 확인**
- [ ] **Step 3: 구현.** 작업 트리와 로컬 브랜치를 건드리지 않고 임시 인덱스로 커밋을 만든다.

```
now를 한 번 읽어 date 결정
초안 검증 → 문제 있으면 rejected
반복(최대 3회):
  git fetch origin main
  origin/main에 reports/<date>.json이 있으면: 내용 같음 → already, 다름 → (replace 아니면) rejected
  초안의 토픽에 select_topics를 다시 적용(순서·점수 확정)하고 date 기입, prev_date = origin/main의 가장 늦은 기존 날짜
  GIT_INDEX_FILE=임시 로 git read-tree origin/main
  네 파일을 git hash-object -w 후 git update-index --add --cacheinfo
  git write-tree → git commit-tree -p origin/main -m "<date> 리포트"
  check_only면 여기서 checked 반환
  git push origin <sha>:refs/heads/main → 성공이면 published
  거절이면 다시
failed
```

- [ ] **Step 4: 통과 확인** — `python -m unittest tests.test_publish -v`
- [ ] **Step 5: 커밋** — `feat: 발행 module`

### Task 6: 점검

**Files:**
- Create: `tools/check.py`, `tests/test_check.py`, `.github/workflows/check.yml`

**Interfaces:**
- Consumes: `render_page`, `render_archive`, `validate`, `load_tiers`, `score`. `load_tiers()`는 매체 이름과 별칭(소문자)마다 `Outlet(name, points)`를 주고, 한 이름이 두 매체에 속하면 `ValueError`를 낸다(#22). 매체가 1티어인지는 표를 직접 뒤지지 않고 `score([{"outlet": 이름}], tiers) == 3`으로 판단한다(별칭·대소문자·공백이 선정과 같게 처리된다).
- Produces: `check(repo: str, today: str, rev: str = "HEAD") -> list[str]`(문제 목록, `rev`의 git 객체를 읽는다). CLI: `python -m tools.check [--today YYYY-MM-DD] [--rev REV]`, 문제가 있으면 한 줄씩 출력하고 종료 코드 1.

- [ ] **Step 1: 실패하는 테스트 작성**

```python
def test_clean_repo_has_no_problems(self): ...
def test_missing_today_is_reported(self): ...        # "오늘(2026-12-24) 리포트가 없음"
def test_index_differs_from_newest_page(self): ...   # "최신본이 2026-12-24.html과 다름"
def test_page_differs_from_rendered_record(self): ...# "2026-12-20.html이 기록과 다름"
def test_archive_list_out_of_date(self): ...
def test_thin_report_by_topic_count(self): ...       # 토픽 4건 → "얇은 리포트: 토픽 4건"
def test_thin_report_by_no_tier1(self): ...          # collection에 닿은 1티어 0 → "얇은 리포트: 1티어 매체 0곳"
def test_tier1_falls_back_to_sources_without_collection(self): ...  # collection이 없으면 토픽 출처의 매체로 판단
def test_legacy_records_are_not_judged_thin(self): ...
def test_only_todays_record_is_judged_thin(self): ...
```

- [ ] **Step 2: 실패 확인, 구현, 통과 확인.**
- [ ] **Step 3: 워크플로 작성.**

```yaml
on:
  push: {branches: [main]}
  pull_request:
permissions: {contents: read, issues: write}
```

  job은 `python -m unittest discover -s tests`를 돌리고, `schedule`일 때만 `python -m tools.check`를 돌린다. `schedule` 트리거(`cron: "10 23 * * *"`, 08:10 KST)는 Task 9에서 프롬프트를 교체한 날 추가한다. 그 전에 켜면 옛 방식으로 발행된 날마다 이슈가 열린다. 문제가 있으면 `gh issue create --label needs-triage --title "점검: <날짜>"`로 출력 전문을 본문에 넣는다. 같은 제목의 열린 이슈가 있으면 댓글을 단다.
- [ ] **Step 4: 커밋** — `feat: 점검과 워크플로`

### Task 7: 레시피

**Files:**
- Create: `RECIPE.md`, `docs/routine-prompt-2026-06-01.md`
- Modify: `README.md`(레시피와 tools의 위치). `CLAUDE.md`는 Task 9에서 고친다(옛 프롬프트로 도는 실행이 읽기 때문).

- [ ] **Step 1: 프롬프트 원문을 `docs/routine-prompt-2026-06-01.md`에 글자 그대로 저장.**
- [ ] **Step 2: `RECIPE.md` 작성.** 프롬프트의 서두, §1 수집, §3 제외, §4 출력 구성의 문장은 그대로 옮긴다. 바뀌는 것만 적는다.
  - §2 토픽 선정: 기사를 토픽으로 묶어 `candidates.json`(토픽별 `sources`)을 쓰고 `python3 -m tools.selection candidates.json`을 부른다. 출력에 있는 토픽만 요약한다. 점수는 계산하지 않는다.
  - §4: HTML을 쓰지 않는다. 위 "리포트 기록의 형식"대로 `draft.json`을 쓴다. `date`와 `score`는 쓰지 않는다. 매체에 닿지 못했으면 `collection`에 적고 `note`에 한 줄로 밝힌다.
  - §5 발행: `python3 -m tools.publish draft.json`을 부른다. 결과가 거부이면 사유가 가리키는 칸을 고쳐 한 번 더 부른다. 실패이면 아무것도 고치지 말고 사유를 최종 메시지로 남기고 끝낸다. `git` 명령과 `index.html`·`YYYY-MM-DD.html`·`reports/` 직접 쓰기는 금지.
  - 시험 실행: 이 PC에서는 `python -m tools.publish draft.json --check-only`.
- [ ] **Step 3: 커밋** — `docs: 레시피를 저장소로`

### Task 8: 시험 실행

- [ ] **Step 1: 이 PC에서 레시피를 따라 `draft.json`을 만들고 `--check-only`로 돌린다.** 결과가 `checked`이고, 렌더된 페이지를 브라우저로 열어 확인한다.
- [ ] **Step 2: 사용자에게 PR을 요청받아 `main`에 합친다.** 이 시점의 예약 루틴은 아직 옛 프롬프트라 `index.html`과 날짜별 페이지를 직접 쓴다. 점검의 예약 실행은 아직 꺼져 있으므로 이슈는 열리지 않는다.
- [ ] **Step 3: 클라우드에서 "RECIPE.md를 따르되 발행은 `--check-only`로"라는 일회성 실행을 돌려 로그를 확인한다.** 사용자 확인 후 진행.

### Task 9: 루틴 프롬프트 교체

- [ ] **Step 1: 교체할 프롬프트를 사용자에게 보여 주고 확인받는다.**

```
당신은 매일 한국 시간 07:00에 실행되는 자동 에이전트다. 클론된 저장소 루트의 RECIPE.md를 읽고 그대로 수행한다. 발행은 RECIPE.md가 정한 명령으로만 하고, git 명령을 직접 실행하지 않는다.
```

- [ ] **Step 2: 확인 후 예약 루틴을 갱신한다.** 옛 프롬프트 방식으로 발행된 날(Task 8 Step 2와 이 사이)의 페이지는 `migrate.py`로 기록에 옮긴다.
- [ ] **Step 2b: 워크플로에 `schedule` 트리거를 추가하고 `CLAUDE.md`에 레시피 위치를 적는다.**
- [ ] **Step 3: 다음 날 아침 실행 로그와 점검 결과를 확인한다.** 문제가 있으면 `docs/routine-prompt-2026-06-01.md`의 원문으로 되돌린다.

---

## 이 계획에 없는 것

- 수집 module(피드 읽기): 실행 환경의 도메인 허용 실험 결과를 본 뒤 별도 계획으로 한다. 이 계획에서는 실행이 지금처럼 검색으로 수집하고 `collection`과 `sources`만 기록에 적는다.
- 루틴의 모델 설정, 티어표의 매체 구성 변경.
