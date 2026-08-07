# AI 뉴스 트렌드 및 종합 분석 리포트

외부 뉴스 데이터를 수집하고 정제한 뒤, AI 요약·분석과 시각화 리포트 생성을 수행하는 CLI 기반 Python 데이터 파이프라인입니다.

> 현재 저장소에는 과제 안내 문서가 포함되어 있으며, 아래 문서는 구현 시 사용할 기능과 실행 방법을 정의합니다.

## 주요 기능

- 뉴스 API/RSS 및 웹 크롤링을 통한 뉴스 수집
- `raw` 데이터와 `clean` 데이터의 분리 저장
- 필수 필드 검증, 텍스트 정규화, 날짜 통일, 결측값 처리
- 중복 뉴스 `skip` 또는 `upsert` 처리
- AI 기반 뉴스 요약 및 기간·카테고리별 인사이트 분석
- 카테고리별 분포와 일자별 수집 추이 시각화
- 품질 지표, TOP N 집계, AI 인사이트가 포함된 리포트 생성
- CSV, JSONL, Excel 형식 내보내기
- INFO/WARNING/ERROR 레벨 로깅

## 개발 환경

- Python 3.10 이상
- 영구 저장소: SQLite 또는 JSONL
- AI API: 공식 SDK 또는 `requests`

## 설치

```bash
python -m venv .venv

# Windows PowerShell
.\.venv\Scripts\Activate.ps1

# macOS/Linux
source .venv/bin/activate

pip install -r requirements.txt
```

## 설정

API 키와 뉴스 소스 URL은 코드에 직접 작성하지 않습니다. `config.json` 또는 환경변수로 관리합니다.

```json
{
  "news": {
    "source": "rss",
    "source_url": "https://example.com/rss",
    "duplicate_policy": "skip",
    "request_timeout": 10,
    "request_delay": 1
  },
  "ai": {
    "api_key_env": "OPENAI_API_KEY",
    "model": "gpt-4o-mini"
  },
  "storage": {
    "database": "data/news.db",
    "raw_dir": "data/raw",
    "clean_dir": "data/clean",
    "report_dir": "output/reports",
    "chart_dir": "output/charts"
  }
}
```

PowerShell 환경변수 설정 예시:

```powershell
$env:OPENAI_API_KEY = "발급받은_API_키"
```

## CLI 사용법

기본 실행 형식은 다음과 같습니다.

```bash
python main.py <command> [options]
```

### 뉴스 수집

```bash
python main.py fetch --source rss --limit 20
python main.py fetch --source crawler --category IT --limit 20
```

수집 원본에는 수집 시각, 소스 정보, 수집 방법을 함께 기록합니다. HTTP 요청에는 타임아웃과 오류 처리를 적용하며, 크롤링 대상의 이용 정책과 요청 제한을 준수합니다.

### 데이터 정제

```bash
python main.py clean --duplicate-policy skip
python main.py clean --duplicate-policy upsert
```

### AI 요약

```bash
python main.py summarize --unsummarized --limit 10
python main.py summarize --id 42
python main.py summarize --all
```

이미 요약된 뉴스는 기본적으로 건너뛰며, API 호출 실패는 로그로 남기고 다음 항목을 계속 처리합니다.

### AI 인사이트 분석

```bash
python main.py analyze \
  --date-from 2026-01-01 \
  --date-to 2026-01-10 \
  --category IT
```

분석 결과에는 주요 트렌드, 핵심 키워드, 공통점·차이점, 시사점 중 2개 이상을 포함합니다.

### 리포트 생성

```bash
python main.py report --format md
python main.py report --format txt --output output/reports/news_report.txt
```

리포트에는 품질 지표 2개 이상, TOP N 집계, AI 인사이트 분석 결과를 포함합니다. 카테고리별 뉴스 수와 일자별 수집 추이 차트는 PNG로 저장합니다.

### 데이터 내보내기

```bash
python main.py export --format csv --status summarized
python main.py export --format jsonl
python main.py export --format excel --category IT
```

CSV, JSONL, Excel 중 최소 2개 형식을 지원하며, 카테고리·날짜·요약 상태 등의 필터를 사용할 수 있습니다.

## 권장 프로젝트 구조

```text
.
├── main.py                    # argparse 기반 CLI 진입점
├── config.json                # 로컬 설정 파일
├── requirements.txt
├── src/
│   ├── collectors/            # API/RSS 및 크롤러
│   ├── processors/            # 정제 및 중복 처리
│   ├── ai/                    # 요약 및 인사이트 분석
│   ├── reports/               # 차트 및 리포트 생성
│   └── storage/               # SQLite/JSONL 저장소
├── data/
│   ├── raw/
│   ├── clean/
│   └── news.db
├── output/
│   ├── charts/
│   ├── exports/
│   └── reports/
└── tests/
```

## 정기 실행

### Windows 작업 스케줄러

작업 스케줄러에서 `python.exe`를 프로그램으로 등록하고, 인수에 다음과 같은 명령을 지정합니다.

```text
main.py fetch --source rss --limit 20
```

수집 후 정제와 요약까지 자동 실행하려면 배치 파일 또는 PowerShell 스크립트에서 다음 순서로 실행합니다.

```powershell
python main.py fetch --source rss --limit 20
python main.py clean --duplicate-policy skip
python main.py summarize --unsummarized --limit 20
python main.py report --format md
```

### cron

macOS/Linux에서는 `crontab -e`에 아래 작업을 등록할 수 있습니다.

```cron
0 * * * * cd /path/to/project && /path/to/.venv/bin/python main.py fetch --source rss --limit 20
```

## 보너스 기능

- `list`, `show` 명령을 통한 뉴스 목록·상세 조회
- 카테고리, 날짜, 키워드 필터와 페이지네이션
- AI 기반 긍정·부정·중립 감성 분석 및 시각화

## 과제 문서

- [과제 미션 안내](01_document/N2_A2-2%20과제미션.txt)

## 주의 사항

- API 키와 개인정보를 저장소에 커밋하지 않습니다.
- 외부 API의 사용량 및 요금 정책을 확인합니다.
- 크롤링 시 `robots.txt`, 이용약관, 요청 간 지연 및 서버 부하를 준수합니다.
- 생성된 데이터와 리포트에는 출처와 수집 시각을 기록합니다.
