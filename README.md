# AI 뉴스 트렌드 및 종합 분석 리포트

> 평가자용 최종 보고서 · CLI 기반 Python 데이터 파이프라인

## 1. 프로젝트 개요

공개 RSS와 웹 크롤링으로 뉴스를 수집하고, 원본(raw)과 정제(clean) 데이터를 분리 보관한 뒤 Gemini API로 요약·인사이트 분석을 수행합니다. 분석 결과는 SQLite에 영구 저장하고, 차트·보고서·CSV/JSONL/Excel 파일로 출력합니다.

```text
RSS / BeautifulSoup 크롤링
        ↓
data/raw/*.jsonl (원본 보존)
        ↓
정제·검증·중복 처리
        ↓
data/clean/*.jsonl + data/news.db (SQLite)
        ↓
Gemini AI 요약·인사이트 분석
        ↓
PNG 차트 + MD/TXT 보고서 + CSV/JSONL/XLSX
```

## 2. 요구사항 충족 현황

| 과제 요구사항 | 구현 내용 | 근거 파일 | 검증 결과 |
| --- | --- | --- | --- |
| argparse 기반 CLI | `fetch`, `clean`, `summarize`, `analyze`, `report`, `export`와 보너스 `list`, `show` 제공 | `main.py` | `python main.py --help` 정상 출력 확인 |
| RSS 또는 공개 뉴스 API | Google News RSS(XML)를 수집 | `src/collectors.py`의 `fetch_rss` | RSS 수집 및 raw 저장 확인 |
| 뉴스 사이트 크롤링 | BeautifulSoup으로 목록 링크·기사 본문 수집 | `src/collectors.py`의 `fetch_crawler` | 연합뉴스 대상 크롤링 1건 이상 수집 확인 |
| 타임아웃·오류 처리 | 모든 HTTP 요청에 timeout/User-Agent 적용, 요청·파싱 오류 로깅 | `src/collectors.py` | 실패 시 빈 목록 반환 및 ERROR/WARNING 로그 |
| raw/clean 분리 | 수집 직후 JSONL raw 저장, 정제 후 clean JSONL과 SQLite 저장 | `main.py`, `src/storage.py` | `data/raw/`, `data/clean/`, `data/news.db` 생성 확인 |
| 원본 메타데이터 | 수집 시각·소스명·소스 URL·수집 방법을 원본과 함께 보존 | `src/collectors.py` | `raw_20260810.jsonl`에 필수 필드 확인 |
| 데이터 정제 | 필수값 검증, 텍스트 공백 정규화, 날짜 ISO 통일, 결측값 처리 | `src/processors.py` | 잘못된 기사 제외, 제목만 있으면 본문으로 보완 |
| 중복 처리 | URL 또는 제목+본문 SHA-256 해시 기준 `skip`/`upsert` | `src/storage.py` | `clean --duplicate-policy skip|upsert` 지원 |
| AI 요약 | Gemini API에 본문 전달, 3문장 이내 한국어 요약 저장 | `src/ai_service.py`, `main.py` | `.env` 로딩 및 Gemini API 연결 확인 |
| 요약 대상 선택 | `--all`, `--id`, `--unsummarized`, `--force` 제공 | `main.py` | argparse 옵션 등록 확인 |
| AI 인사이트 분석 | 트렌드·키워드·공통점/차이점·시사점 분석 후 SQLite 저장 | `src/ai_service.py`, `src/storage.py` | `insights` 테이블 저장 확인 |
| 차트 2종 | 카테고리별 뉴스 수, 일자별 수집 추이 PNG 생성 및 한글 폰트 적용 | `src/reporting.py` | `output/charts/`에 PNG 2개 생성 확인 |
| 최종 보고서 | 품질 지표 3개, TOP N 카테고리, AI 인사이트를 MD/TXT로 생성 | `src/reporting.py` | `output/reports/`에 MD·TXT 산출물 확인 |
| 데이터 내보내기 | CSV, JSONL, Excel 지원 및 `--status` 필터 제공 | `src/reporting.py`, `main.py` | `output/exports/`에 CSV·XLSX·JSONL 산출물 확인 |
| 설정·로깅 | `config.json`, `.env`, `logging` 기반 INFO/WARNING/ERROR 기록 | `src/settings.py`, `config.json` | `logs/app.log` 생성 확인 |
| 영구 저장·모듈 분리 | JSONL·SQLite 사용, 역할별 5개 이상 모듈 분리 | `src/` | 메모리만 사용하는 구조가 아님 |

## 3. 핵심 구현 코드

### 3-1. 방법 1 — 공개 RSS 수집

Google News RSS의 XML을 읽고, 기사별 발행처 정보를 함께 raw 데이터로 만듭니다.

```python
# src/collectors.py
source = entry.find("source")
source_name = source.text.strip() if source is not None and source.text else channel_title
source_url = source.get("url") if source is not None else feed_url

_make_raw_item(
    title=entry.findtext("title", default=""),
    url=entry.findtext("link", default=""),
    content=entry.findtext("description", default=""),
    published_at=published_at,
    source_name=source_name,
    source_url=source_url,
    method="rss",
)
```

### 3-2. 방법 2 — BeautifulSoup 크롤링

뉴스 목록에서 기사 링크를 찾고, 각 기사 페이지의 문단을 합쳐 본문을 수집합니다. 기사 간 요청 지연도 적용합니다.

```python
# src/collectors.py
for link in soup.select("article a[href], .news-list a[href], h2 a[href], h3 a[href]"):
    title = link.get_text(" ", strip=True)
    article_url = urljoin(list_url, link.get("href", ""))

content = _article_text(article_url, config)
time.sleep(delay)
```

### 3-3. raw 저장소의 추적 정보

```python
# src/collectors.py
{
    "source_name": source_name,
    "source_url": source_url or "",
    "collection_method": method,  # rss 또는 crawler
    "collected_at": datetime.now(timezone.utc).isoformat(),
}
```

수집 직후에는 날짜별 JSONL에 그대로 저장합니다.

```python
# src/storage.py
path = raw_dir / f"raw_{datetime.now().strftime('%Y%m%d')}.jsonl"
with path.open("a", encoding="utf-8") as file:
    for item in items:
        file.write(json.dumps(item, ensure_ascii=False) + "\n")
```

### 3-4. 정제 및 중복 처리

```python
# src/processors.py — 텍스트·날짜 정규화 및 필수값 검증
title = _normalize_text(raw.get("title"))
content = _normalize_text(raw.get("content"))
if not title or not content:
    return None

# src/storage.py — URL 또는 제목+본문 기준 중복 지문 생성
key = item.get("url") or f"{item['title']}|{item['content']}"
return hashlib.sha256(key.encode("utf-8")).hexdigest()
```

### 3-5. Gemini API 요약 및 인사이트 분석

API 키는 코드가 아닌 `.env`의 `GEMINI_API_KEY`에서 읽습니다. 이미 요약된 뉴스는 기본적으로 건너뜁니다.

```python
# src/ai_service.py
response = requests.post(
    self.config["base_url"],
    headers={"Authorization": f"Bearer {self.api_key}"},
    json={
        "model": self.config["model"],
        "messages": [{"role": "user", "content": prompt}],
    },
    timeout=45,
)
```

인사이트 프롬프트는 아래 네 항목을 반드시 요청합니다.

```text
주요 트렌드 / 핵심 키워드 / 공통점과 차이점 / 시사점
```

### 3-6. 시각화와 최종 보고서

```python
# src/reporting.py
ax.bar(category_counts.keys(), category_counts.values())  # 카테고리별 뉴스 수
ax.plot(ordered_dates, [date_counts[d] for d in ordered_dates], marker="o")  # 일자별 추이
```

보고서에는 요약 완료율, 기사 링크 보유율, 카테고리 입력률의 3개 품질 지표와 TOP N 카테고리, 가장 최근의 AI 인사이트를 포함합니다.

## 4. 실제 검증 결과

2026-08-10 기준으로 확인한 결과입니다.

| 검증 항목 | 결과 |
| --- | --- |
| RSS + 크롤러 실제 실행 | `python main.py fetch --source all --limit 1 --category IT` 실행 성공 |
| raw 필수 메타데이터 | RSS와 크롤러 레코드 모두 `source_name`, `source_url`, `collection_method`, `collected_at` 확인 |
| SQLite 저장 현황 | 뉴스 5건: RSS 3건, 크롤러 2건 |
| AI 처리 현황 | 요약 3건, 인사이트 1건 저장 확인 |
| Gemini API 연결 | `.env` 로드 후 실제 API 응답 성공 확인 |
| 차트 산출물 | `news_by_category.png`, `news_by_date.png` 생성 확인 |
| 내보내기 산출물 | CSV, Excel, JSONL 생성 확인 |
| 문법/CLI | `python -m compileall -q src`, `python main.py --help` 성공 |

확인 가능한 주요 산출물은 다음과 같습니다.

```text
data/raw/raw_20260810.jsonl
output/charts/news_by_category.png
output/charts/news_by_date.png
output/reports/news_report_20260808_055542.md
output/exports/news_export_20260808_055529.csv
output/exports/news_export_20260808_055530.xlsx
```

## 5. 실행 방법

### 5-1. 설치 및 환경변수

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

프로젝트 루트 `.env` 파일에 키를 설정합니다. `.env`는 `.gitignore`에 포함되어 있습니다.

```env
GEMINI_API_KEY=발급받은_Gemini_API_키
```

### 5-2. 전체 파이프라인 실행

```powershell
# 1) RSS·크롤링 수집 → data/raw/
python main.py fetch --source all --limit 10 --category IT

# 2) 정제·중복 처리 → data/clean/ + SQLite
python main.py clean --duplicate-policy skip

# 3) 미요약 뉴스 요약
python main.py summarize --unsummarized --limit 10

# 4) 카테고리별 인사이트 분석
python main.py analyze --category IT --limit 30

# 5) 차트와 Markdown 보고서 생성
python main.py report --format md

# 6) 요약 완료 뉴스 Excel 내보내기
python main.py export --format excel --status summarized
```

### 5-3. 주요 CLI 옵션

| 명령 | 자주 쓰는 옵션 | 설명 |
| --- | --- | --- |
| `fetch` | `--source rss|crawler|all`, `--limit`, `--category` | 뉴스 수집 |
| `clean` | `--duplicate-policy skip|upsert` | 원본 정제·중복 처리 |
| `summarize` | `--all`, `--id`, `--unsummarized`, `--force`, `--limit` | AI 요약 대상 선택 |
| `analyze` | `--category`, `--date-from`, `--date-to`, `--limit` | 조건별 인사이트 분석 |
| `report` | `--format md|txt`, `--top-n` | 차트·보고서 생성 |
| `export` | `--format csv|jsonl|excel`, `--status` | 데이터 내보내기 |
| `list`, `show` | `--keyword`, `--page`, `--page-size` | 보너스: 목록·상세 조회 |

## 6. 설정, 안전성, 운영 고려사항

- `config.json`에서 RSS URL, 크롤링 대상, 요청 제한 시간, 요청 지연, 중복 정책, 모델을 관리합니다.
- API 키는 `.env`로 분리하며 코드와 Git에 저장하지 않습니다.
- 네트워크 오류·RSS 파싱 오류·AI API 오류는 로그에 남기고 해당 항목을 안전하게 건너뜁니다.
- `logs/app.log`에는 INFO/WARNING/ERROR 실행 기록이 남습니다.
- 크롤링 전 대상 사이트의 이용약관과 `robots.txt`를 확인하고, 과도한 요청을 피하기 위해 작은 `--limit`과 요청 지연을 사용합니다.

## 7. 프로젝트 구조

```text
main.py                 # argparse CLI 진입점
config.json             # 뉴스 소스, AI 모델, 저장 경로 설정
.env                    # GEMINI_API_KEY (Git 추적 제외)
src/
├── collectors.py       # RSS·BeautifulSoup 크롤링
├── processors.py       # 검증·정규화
├── storage.py          # JSONL·SQLite 영구 저장
├── ai_service.py       # Gemini API 요약·인사이트
├── reporting.py        # 차트·보고서·내보내기
└── settings.py         # 설정·디렉터리·로깅
data/raw/               # 수집 직후 원본 JSONL
data/clean/             # 정제 완료 JSONL
data/news.db            # 뉴스·인사이트 SQLite DB
output/                 # charts, reports, exports
logs/app.log            # 실행 로그
```

## 8. 보너스 구현 및 정기 실행 안내

- `list`: 카테고리·날짜·키워드·상태 필터와 페이지네이션으로 뉴스 목록을 조회합니다.
- `show`: 뉴스 ID로 제목, 출처, 본문, 요약을 조회합니다.
- Windows 작업 스케줄러에 아래 인수를 등록하면 정기 RSS 수집을 구성할 수 있습니다.

```text
main.py fetch --source rss --limit 20 --category IT
```
