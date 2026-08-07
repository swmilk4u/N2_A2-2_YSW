# AI 뉴스 트렌드 및 종합 분석 리포트

RSS와 웹 크롤링으로 뉴스를 모으고, 데이터를 정리한 뒤 AI로 요약·분석하여 차트와 보고서로 만드는 Python CLI 프로젝트입니다. 웹 화면 없이 명령어만으로 전체 과정을 실행합니다.

## 1. 프로젝트 흐름

```text
RSS / 웹 크롤링
      ↓
raw JSONL 원본 저장
      ↓
검증 · 정규화 · 중복 처리
      ↓
clean JSONL + SQLite 영구 저장
      ↓
AI 요약 · AI 인사이트 분석
      ↓
차트 · Markdown/TXT 보고서 · CSV/JSONL/Excel 내보내기
```

`raw`는 수집 직후의 원본을 보관하는 공간입니다. 문제가 생겼을 때 원래 데이터를 다시 확인할 수 있습니다. `clean`과 SQLite에는 필수 정보 검사, 공백 정리, 날짜 형식 통일, 중복 제거를 마친 데이터를 저장합니다.

## 2. 구현한 기능

| 과제 요구사항 | 구현 내용 |
| --- | --- |
| CLI | `argparse` 기반의 `fetch`, `clean`, `summarize`, `analyze`, `report`, `export` 명령 |
| RSS 수집 | Google News RSS에서 제목, 링크, 요약, 발행일을 수집 |
| 웹 크롤링 | BeautifulSoup으로 뉴스 목록과 기사 문단을 읽음 |
| 오류 처리 | 모든 HTTP 요청에 User-Agent와 시간 제한을 적용하고 오류를 로그에 기록 |
| 원본/정제 분리 | `data/raw/*.jsonl`, `data/clean/*.jsonl`, `data/news.db`를 구분하여 저장 |
| 중복 처리 | 링크 또는 제목·본문의 SHA-256 지문으로 `skip` 또는 `upsert` 처리 |
| AI 요약 | `--all`, `--id`, `--unsummarized` 대상 선택과 이미 요약된 뉴스 기본 건너뛰기 |
| AI 분석 | 기간·카테고리 뉴스에 대해 주요 트렌드, 핵심 키워드, 공통점/차이점, 시사점 분석 |
| 시각화 | 카테고리별 뉴스 수, 일자별 뉴스 수집 추이 PNG 2종 생성 및 한글 글꼴 적용 |
| 리포트 | 품질 지표 3개, TOP N 카테고리, 저장된 AI 인사이트를 Markdown/TXT로 출력 |
| 내보내기 | CSV, JSONL, Excel(`.xlsx`) 지원과 `--status summarized` 필터 |
| 보너스 | `list`, `show` 명령, 카테고리·날짜·키워드·페이지네이션 조회 |

## 3. 폴더 구조

```text
.
├── main.py                 # 모든 CLI 명령의 시작점
├── config.json             # URL, API 키 환경변수 이름, 저장 경로 설정
├── requirements.txt        # 필요한 외부 라이브러리
├── src/
│   ├── collectors.py       # RSS와 웹 크롤러
│   ├── processors.py       # 텍스트·날짜 정제
│   ├── storage.py          # SQLite 및 JSONL 저장
│   ├── ai_service.py       # OpenAI Responses API 호출
│   ├── reporting.py        # 차트, 보고서, 내보내기
│   └── settings.py         # 설정, 폴더, 로그 준비
├── data/
│   ├── raw/                # 수집 직후 원본 JSONL
│   ├── clean/              # 정제 성공 JSONL
│   └── news.db             # SQLite 영구 저장소
├── output/
│   ├── charts/             # PNG 차트
│   ├── exports/            # CSV/JSONL/Excel
│   └── reports/            # Markdown/TXT 보고서
└── logs/app.log            # 실행 로그
```

코드에는 데이터가 어떤 단계로 이동하는지 이해하기 쉽게 짧은 한글 주석과 함수 설명을 넣었습니다.

## 4. 설치 및 설정

Python 3.10 이상이 필요합니다.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

`config.json`에서 RSS 주소, 크롤링 목록 주소, 요청 시간 제한, 중복 정책을 바꿀 수 있습니다. 기본 크롤러 주소는 연합뉴스 메인입니다. 사이트 구조나 이용 정책이 바뀌면 `src/collectors.py`의 CSS 선택자와 URL을 해당 사이트에 맞게 조정해야 합니다.

AI 기능을 사용하려면 API 키를 코드가 아닌 환경변수에 저장합니다.

```powershell
$env:OPENAI_API_KEY = "발급받은_API_키"
```

AI 키가 없거나 API 요청이 실패하면 프로그램은 멈추지 않고 해당 뉴스만 건너뛰며 `logs/app.log`에 이유를 기록합니다.

## 5. 실행 방법

### 1) 뉴스 수집

```powershell
python main.py fetch --source rss --limit 10 --category IT
python main.py fetch --source crawler --limit 10 --category IT
python main.py fetch --source all --limit 10
```

`--source`는 `rss`, `crawler`, `all` 중 하나입니다. 크롤링은 사이트 이용약관과 `robots.txt`를 확인하고, `config.json`의 요청 간격을 지켜 사용합니다.

### 2) 데이터 정제와 중복 처리

```powershell
python main.py clean --duplicate-policy skip
python main.py clean --duplicate-policy upsert
```

`skip`은 같은 기사를 건너뛰고, `upsert`는 새 수집 값으로 기존 기사를 갱신합니다.

### 3) AI 요약과 인사이트 분석

```powershell
python main.py summarize --unsummarized --limit 10
python main.py summarize --id 1
python main.py summarize --all --force

python main.py analyze --date-from 2026-01-01 --date-to 2026-01-10 --category IT
```

### 4) 차트·리포트·데이터 파일 만들기

```powershell
python main.py report --format md
python main.py report --format txt

python main.py export --format csv --status summarized
python main.py export --format jsonl
python main.py export --format excel
```

리포트에는 다음 항목이 포함됩니다.

- 요약 완료율, 기사 링크 보유율, 카테고리 입력률
- TOP N 카테고리 집계
- 가장 최근에 저장된 AI 인사이트
- `output/charts/news_by_category.png`
- `output/charts/news_by_date.png`

### 5) 보너스 조회 명령

```powershell
python main.py list --category IT --keyword AI --page 1 --page-size 10
python main.py show 1
```

## 6. 검증 결과

2026-08-08에 다음 명령을 실제 실행해 확인했습니다.

```powershell
python main.py fetch --source rss --limit 3 --category IT
python main.py fetch --source crawler --limit 2 --category IT
python main.py clean --duplicate-policy skip
python main.py list --category IT
python main.py export --format csv --status unsummarized
python main.py export --format excel
python main.py report --format txt
```

검증 결과:

- RSS 3건과 웹 크롤러 2건을 수집했습니다.
- 총 5건이 raw JSONL, clean JSONL, SQLite에 저장됐습니다.
- CSV와 Excel 파일을 생성했습니다.
- 카테고리별 뉴스 수 및 일자별 수집 추이 PNG 차트를 생성했습니다.
- 품질 지표와 TOP N 집계가 포함된 TXT/Markdown 보고서를 생성했습니다.
- `OPENAI_API_KEY`가 없는 상태에서 요약·분석 명령을 실행해, 오류를 남기고 안전하게 건너뛰는 처리를 확인했습니다. 실제 AI 결과 생성은 유효한 API 키 설정 후 실행할 수 있습니다.

## 7. 정기 실행

Windows 작업 스케줄러에서 프로그램을 `python.exe`로 지정하고, 인수에 아래처럼 입력하면 정기 수집을 할 수 있습니다.

```text
main.py fetch --source rss --limit 20 --category IT
```

수집부터 보고서까지 연속 실행하려면 PowerShell 스크립트에 다음을 작성해 작업 스케줄러에 등록합니다.

```powershell
python main.py fetch --source rss --limit 20 --category IT
python main.py clean --duplicate-policy skip
python main.py summarize --unsummarized --limit 20
python main.py analyze --category IT --limit 20
python main.py report --format md
```

macOS/Linux에서는 `crontab -e`에 다음처럼 등록할 수 있습니다.

```cron
0 9 * * * cd /path/to/project && /path/to/.venv/bin/python main.py fetch --source rss --limit 20 --category IT
```

## 8. 주의 사항

- API 키와 생성 데이터, 로그는 `.gitignore`로 Git 추적에서 제외합니다.
- 외부 뉴스의 저작권, robots.txt, 서비스 이용약관과 API 사용량 정책을 준수합니다.
- 뉴스 사이트의 HTML 구조는 바뀔 수 있으므로 크롤러 CSS 선택자는 필요할 때 수정합니다.
- 본 프로젝트는 학습 목적의 CLI 데이터 파이프라인입니다.

## 과제 문서

- [N2_A2-2 과제미션](01_document/N2_A2-2%20과제미션.txt)