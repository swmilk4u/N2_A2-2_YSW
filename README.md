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

## 2-1. 과제 목표 질의응답

### Q1. API/RSS 방식과 크롤링 방식의 장단점은 무엇인가요?

**A.** RSS는 제공자가 정해 둔 XML 형식을 받아오므로 구현이 단순하고, 제목·링크·발행일 같은 메타데이터를 안정적으로 얻을 수 있습니다. 반면 RSS가 제공하는 항목과 본문 길이에 제한이 있고, 사이트가 RSS를 제공해야 합니다. 크롤링은 RSS가 없는 웹페이지에서도 목록·본문을 수집할 수 있어 유연하지만, 사이트별 HTML 구조와 정책이 달라 선택자 유지보수가 필요하며 요청 지연과 이용약관 준수가 필요합니다. 이 프로젝트는 두 방식을 모두 구현했습니다. RSS는 `fetch_rss`, 크롤링은 BeautifulSoup 기반 `fetch_crawler`가 담당합니다.

### Q2. 외부 데이터를 수집할 때 타임아웃과 응답 실패는 어떻게 처리했나요?

**A.** 모든 HTTP 요청을 `_request()` 함수로 통일해 `config.json`의 `request_timeout`, `user_agent`를 적용합니다. RSS 요청 실패와 XML 파싱 실패는 `except (requests.RequestException, ET.ParseError)`에서 ERROR 로그를 남기고 빈 목록을 반환합니다. 크롤링 기사 요청 실패도 WARNING 로그를 남기고 빈 본문으로 처리해 전체 수집 작업이 중단되지 않게 했습니다. 기사별 크롤링 사이에는 `request_delay_seconds`만큼 대기합니다.

```python
# src/collectors.py
return requests.get(url, headers={"User-Agent": news_config["user_agent"]}, timeout=news_config["request_timeout"])
```

### Q3. raw 데이터와 clean 데이터를 분리하는 이유와 역할은 무엇인가요?

**A.** raw는 수집 직후 원본을 보존하는 저장소입니다. 수집 시각, 소스명, 소스 URL, 수집 방법까지 포함하므로 수집 결과를 추적하거나 정제 규칙을 바꿔 다시 처리할 수 있습니다. clean은 필수값 검증, 공백 정규화, 날짜 ISO 형식 통일, 결측값 처리와 중복 제거를 통과한 분석용 데이터입니다. 이 프로젝트는 raw를 `data/raw/*.jsonl`, clean을 `data/clean/*.jsonl`에 저장하며, clean 데이터는 `data/news.db`에도 SQLite로 영구 저장합니다.

### Q4. AI API로 텍스트를 요약·분석하는 흐름은 무엇인가요?

**A.** `.env`의 `GEMINI_API_KEY`를 로드하고, `config.json`의 모델·엔드포인트를 이용해 Gemini OpenAI 호환 API를 호출합니다. `summarize`는 선택된 기사 본문을 프롬프트로 보내 3문장 이내 요약을 받고, 결과를 SQLite의 `summary`에 저장합니다. `analyze`는 기간·카테고리 조건으로 기사를 조회해 주요 트렌드, 핵심 키워드, 공통점/차이점, 시사점을 요청하고 `insights` 테이블에 저장합니다. 키가 없거나 API 호출이 실패하면 로그를 남기고 해당 항목만 건너뜁니다.

### Q5. 수집 데이터를 집계하고 matplotlib으로 시각화하는 과정은 무엇인가요?

**A.** SQLite에서 조회한 뉴스 목록을 `Counter`로 카테고리와 날짜별로 집계합니다. `create_charts()`는 `matplotlib`으로 카테고리별 뉴스 수 막대그래프와 일자별 뉴스 수집 추이 선그래프를 생성해 `output/charts/`에 PNG로 저장합니다. Windows 환경에서는 `Malgun Gothic`을 우선 적용해 한글이 깨지지 않도록 했습니다. 최종 보고서에는 요약 완료율·기사 링크 보유율·카테고리 입력률, TOP N 카테고리, 최신 AI 인사이트를 함께 포함합니다. 실제 차트와 표본 분포는 아래 ‘검증 결과 및 주요 산출물’에서 확인할 수 있습니다.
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

### 3-2. 방법 2 — BeautifulSoup 크롤링 및 자동 카테고리 분류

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


## 4. 검증 결과 및 주요 산출물

2026-08-10 기준으로 확인한 결과입니다.

| 검증 항목 | 결과 |
| --- | --- |
| RSS + 크롤러 실제 실행 | `python main.py fetch --source all --limit 1 --category IT` 실행 성공 |
| raw 필수 메타데이터 | RSS와 크롤러 레코드 모두 `source_name`, `source_url`, `collection_method`, `collected_at` 확인 |
| SQLite 저장 현황 | 뉴스 54건: RSS 24건, 크롤러 30건 |
| AI 처리 현황 | 요약 3건, 인사이트 3건 저장 확인 |
| Gemini API 연결 | `.env` 로드 후 실제 API 응답 성공 확인 |
| 차트 산출물 | `news_by_category.png`, `news_by_date.png` 생성 확인 |
| 내보내기 산출물 | CSV, Excel, JSONL 생성 확인 |
| 문법/CLI | `python -m compileall -q src`, `python main.py --help` 성공 |

### 산출물과 시각화 결과

평가 시 바로 열어볼 수 있는 파일입니다.

- [수집 원본 JSONL](data/raw/raw_20260810.jsonl)
- [최신 Markdown 보고서](output/reports/news_report_20260810_145117.md)
- [CSV 내보내기](output/exports/news_export_20260808_055529.csv)
- [Excel 내보내기](output/exports/news_export_20260808_055530.xlsx)

### 시각화 표본 보강

크롤러의 기사 링크 선택 범위를 확장해 30건을 수집했고, Google News RSS 날짜 범위 검색으로 2026-08-02부터 2026-08-09까지의 실제 기사 20건을 추가했습니다. 최종 표본은 총 54건이며, 날짜별 분포는 9개 날짜(8월 2일~10일)를 포함합니다. 따라서 아래 차트는 단일 날짜나 단일 카테고리만 보여주는 초기 결과보다 비교 가능한 분포를 제공합니다.

- 수집 방식: RSS 24건, BeautifulSoup 크롤링 30건
- 카테고리: IT 30건, 정치 12건, 사회 5건, 경제 4건, 재난 3건
- 날짜: 2026-08-02부터 2026-08-10까지 9개 날짜

### 시각화 결과

| 카테고리별 뉴스 수 | 일자별 뉴스 수집 추이 |
| --- | --- |
| <img src="output/charts/news_by_category.png" alt="카테고리별 뉴스 수 차트" width="100%"> | <img src="output/charts/news_by_date.png" alt="일자별 뉴스 수집 추이 차트" width="100%"> |

### 감성 분석 결과

![뉴스 감성 분포 차트](output/charts/news_by_sentiment.png)

- 분석 완료: 19/54건
- 긍정 2건 · 부정 6건 · 중립 11건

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

### 5-3. 대표 실행 입·출력 예시

평가자는 아래 순서대로 명령을 실행하거나, 이미 생성된 산출물을 열어 전체 흐름을 빠르게 확인할 수 있습니다.

| 단계 | 입력 명령 | 콘솔에서 확인할 결과 | 생성·갱신 위치 |
| --- | --- | --- | --- |
| 1. 수집 | `python main.py fetch --source crawler --limit 25` | `BeautifulSoup 크롤러에서 25건을 읽었습니다.` | `data/raw/raw_20260810.jsonl` |
| 2. 정제 | `python main.py clean --duplicate-policy skip` | 신규·갱신·중복·오류 건수 로그 | `data/clean/clean_20260810.jsonl`, `data/news.db` |
| 3. 요약 | `python main.py summarize --unsummarized --limit 10` | 기사 ID별 요약 완료 로그 | SQLite `summary` 컬럼 |
| 4. 감성 | `python main.py sentiment --unsentiment --limit 30` | 기사 ID별 긍정·부정·중립 분류 로그 | SQLite `sentiment` 컬럼 |
| 5. 인사이트 | `python main.py analyze --limit 54` | 트렌드·키워드·공통점/차이점·시사점 출력 | SQLite `insights` 테이블 |
| 6. 보고서 | `python main.py report --format md --top-n 5` | 보고서·차트 저장 경로 로그 | `output/reports/`, `output/charts/` |

#### 예시 1 — 크롤링 수집과 raw 저장

```powershell
python main.py fetch --source crawler --limit 25
```

```text
[INFO] BeautifulSoup 크롤러에서 25건을 읽었습니다.
[INFO] 수집 완료: 25건, 원본 저장: data/raw/raw_20260810.jsonl
```

#### 예시 2 — 정제·중복 처리

```powershell
python main.py clean --duplicate-policy skip
```

```text
[INFO] 정제 완료: 신규 20, 갱신 0, 중복 건너뜀 36, 잘못된 데이터 0
[INFO] 정제 데이터 저장: data/clean/clean_20260810.jsonl
```

#### 예시 3 — 감성 분석과 시각화

```powershell
python main.py sentiment --unsentiment --limit 30
python main.py report --format md --top-n 5
```

```text
[INFO] [1/30] ID=34 감성 분석 완료: 부정
[INFO] 감성 분석 완료: 19건 성공
[INFO] 차트 생성: output/charts/news_by_category.png,
                 output/charts/news_by_date.png,
                 output/charts/news_by_sentiment.png
```

API 무료 티어 요청 제한으로 감성 분석이 일부만 완료될 수 있습니다. 이 경우 같은 `--unsentiment` 명령을 다시 실행하면 아직 분류되지 않은 기사만 이어서 처리합니다.

#### 예시 4 — 최종 보고서의 핵심 출력

```powershell
python main.py report --format md --top-n 5
```

```text
분석 대상 뉴스: 54건
TOP 5 카테고리: IT 30건, 정치 12건, 사회 5건, 경제 4건, 재난 3건
생성 차트: 카테고리별 뉴스 수 / 일자별 뉴스 수집 추이 / 뉴스 감성 분포
보고서 저장: output/reports/news_report_20260810_145117.md
```
### 5-4. 주요 CLI 옵션

| 명령 | 자주 쓰는 옵션 | 설명 |
| --- | --- | --- |
| `fetch` | `--source rss|crawler|all`, `--limit`, `--category` | 뉴스 수집 |
| `clean` | `--duplicate-policy skip|upsert` | 원본 정제·중복 처리 |
| `summarize` | `--all`, `--id`, `--unsummarized`, `--force`, `--limit` | AI 요약 대상 선택 |
| `sentiment` | `--all`, `--id`, `--unsentiment`, `--limit` | 보너스: Gemini 감성 분류 및 저장 |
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

## 8. 보너스 과제 대응

| 보너스 과제 | 구현 상태 | 증빙 |
| --- | --- | --- |
| 1. 데이터 조회 CLI | **완료** | `list`, `show` 서브커맨드와 필터·페이지네이션 제공 |
| 2. AI 감성 분석·시각화 | **완료** | `sentiment` CLI, Gemini 분류, SQLite 저장, 감성 분포 PNG 생성 |
| 3. 정기 실행 스케줄링 안내 | **완료** | Windows 작업 스케줄러 등록 절차와 실행 인수 문서화 |

### 8-1. 보너스 1 — 데이터 조회 CLI

`list`는 카테고리, 날짜, 키워드, 요약 상태를 조건으로 목록을 조회하며 `--page`, `--page-size`로 페이지네이션합니다. `show`는 뉴스 ID를 받아 제목·출처·발행일·링크·본문·AI 요약을 상세 출력합니다.

```powershell
# IT 카테고리 목록의 첫 페이지에서 3건 조회
python main.py list --category IT --page 1 --page-size 3

# ID 1 뉴스의 상세 정보 조회
python main.py show 1
```

실행 결과 예시:

```text
[10] (IT, 미요약) youtube 채널
[9] (IT, 미요약) 공감 많은 뉴스
[8] (IT, 미요약) 오래 머문 뉴스

[제목]
[AI는 지금] 챗GPT 무료 '무제한' 선언…오픈AI, 구독 전략 다시 짠다

[출처]
"AI" - Google 뉴스
```

### 8-2. 보너스 2 — AI 감성 분석 및 시각화

`sentiment` 명령은 Gemini API에 기사 제목·본문을 보내고 **긍정 / 부정 / 중립** 중 하나로 분류합니다. 결과는 SQLite `news.sentiment`에 저장되며, `report` 실행 시 `output/charts/news_by_sentiment.png` 감성 분포 차트가 함께 생성됩니다.

```powershell
# 미분석 뉴스만 감성 분류
python main.py sentiment --unsentiment --limit 30

# 특정 기사 재분석
python main.py sentiment --id 1 --force
```

실제 실행 결과: 54건 중 19건이 Gemini로 분류되었습니다. 분포는 **긍정 2건, 부정 6건, 중립 11건**입니다. 무료 티어 요청 제한으로 실패한 항목은 잠시 뒤 같은 `--unsentiment` 명령을 재실행하면 이어서 처리됩니다.

### 8-3. 보너스 3 — 정기 실행 스케줄링 안내

Windows 작업 스케줄러에서 새 작업을 만들고, 프로그램/스크립트에 가상환경의 `python.exe`, 인수에 아래 내용을 입력하면 정기 수집을 구성할 수 있습니다.

```text
main.py fetch --source rss --limit 20 --category IT
```

수집부터 보고서 생성까지 자동화하려면 작업 스케줄러에서 다음 순서의 PowerShell 스크립트를 실행하도록 등록합니다.

```powershell
python main.py fetch --source all --limit 20
python main.py clean --duplicate-policy skip
python main.py summarize --unsummarized --limit 20
python main.py analyze --limit 30
python main.py report --format md
```

실행 기록은 `logs/app.log`에서 확인할 수 있으며, 결과 파일은 `data/raw/`, `data/clean/`, `output/charts/`, `output/reports/`에 저장됩니다.
