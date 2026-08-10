"""AI 뉴스 분석 프로그램의 명령어 창구입니다.

예시: python main.py fetch --source rss --limit 10
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path
from typing import Any

from src.ai_service import AIService
from src.collectors import fetch_crawler, fetch_rss
from src.processors import clean_item
from src.reporting import build_report, create_charts, export_news, write_report
from src.settings import load_config, prepare_directories, project_path, setup_logging
from src.storage import NewsRepository


def read_raw_items(raw_dir: Path) -> list[dict[str, Any]]:
    """raw 폴더의 JSONL 파일을 한 줄씩 읽어 원본 뉴스 목록으로 만듭니다."""
    items = []
    for path in sorted(raw_dir.glob("*.jsonl")):
        with path.open("r", encoding="utf-8") as file:
            for line_number, line in enumerate(file, start=1):
                try:
                    items.append(json.loads(line))
                except json.JSONDecodeError:
                    logging.warning("잘못된 JSON을 건너뜁니다: %s %d번째 줄", path, line_number)
    return items


def append_clean_items(clean_dir: Path, items: list[dict[str, Any]]) -> Path:
    """정제에 성공한 데이터도 JSONL로 남겨 raw/clean 분리를 확인할 수 있게 합니다."""
    from datetime import datetime

    path = clean_dir / f"clean_{datetime.now().strftime('%Y%m%d')}.jsonl"
    with path.open("a", encoding="utf-8") as file:
        for item in items:
            file.write(json.dumps(item, ensure_ascii=False) + "\n")
    return path


def command_fetch(args: argparse.Namespace, config: dict[str, Any], repo: NewsRepository) -> None:
    """선택한 수집 방법으로 원본을 가져와 raw JSONL에 저장합니다."""
    items: list[dict[str, Any]] = []
    if args.source in ("rss", "all"):
        items.extend(fetch_rss(config, args.limit, args.category))
    if args.source in ("crawler", "all"):
        items.extend(fetch_crawler(config, args.limit, args.category))
    if not items:
        logging.warning("저장할 뉴스가 없습니다. URL, 네트워크, 사이트 정책을 확인하세요.")
        return
    raw_path = repo.save_raw(project_path(config["storage"]["raw_dir"]), items)
    logging.info("수집 완료: %d건, 원본 저장: %s", len(items), raw_path)


def command_clean(args: argparse.Namespace, config: dict[str, Any], repo: NewsRepository) -> None:
    """raw JSONL을 검증·정규화해 SQLite와 clean JSONL에 저장합니다."""
    raw_items = read_raw_items(project_path(config["storage"]["raw_dir"]))
    policy = args.duplicate_policy or config["news"]["duplicate_policy"]
    counts = {"inserted": 0, "updated": 0, "skipped": 0, "invalid": 0}
    clean_items = []
    for raw in raw_items:
        item = clean_item(raw)
        if not item:
            counts["invalid"] += 1
            continue
        result = repo.upsert_news(item, policy)
        counts[result] += 1
        if result in ("inserted", "updated"):
            clean_items.append(item)
    clean_path = append_clean_items(project_path(config["storage"]["clean_dir"]), clean_items) if clean_items else None
    logging.info("정제 완료: 신규 %d, 갱신 %d, 중복 건너뜀 %d, 잘못된 데이터 %d", counts["inserted"], counts["updated"], counts["skipped"], counts["invalid"])
    if clean_path:
        logging.info("정제 데이터 저장: %s", clean_path)


def command_summarize(args: argparse.Namespace, config: dict[str, Any], repo: NewsRepository) -> None:
    """선택된 뉴스에만 AI 요약을 요청하고 결과를 SQLite에 저장합니다."""
    if args.id is not None:
        item = repo.get_news(args.id)
        items = [item] if item else []
    elif args.all:
        items = repo.fetch_news(limit=args.limit)
    else:
        items = repo.fetch_news(status="unsummarized", limit=args.limit)
    if not items:
        logging.warning("요약할 뉴스가 없습니다.")
        return
    ai = AIService(config)
    success = 0
    for index, item in enumerate(items, start=1):
        if item.get("summary") and not args.force:
            logging.info("[%d/%d] ID=%d는 이미 요약되어 건너뜁니다.", index, len(items), item["id"])
            continue
        summary = ai.summarize(item)
        if summary:
            repo.update_summary(item["id"], summary)
            success += 1
            logging.info("[%d/%d] ID=%d 요약 완료", index, len(items), item["id"])
        else:
            logging.warning("[%d/%d] ID=%d 요약 실패, 건너뜀", index, len(items), item["id"])
    logging.info("요약 완료: %d건 성공", success)


def command_sentiment(args: argparse.Namespace, config: dict[str, Any], repo: NewsRepository) -> None:
    """보너스: Gemini로 뉴스 감성을 분석해 저장합니다."""
    if args.id is not None:
        item = repo.get_news(args.id)
        items = [item] if item else []
    elif args.all:
        items = repo.fetch_news(limit=args.limit)
    else:
        items = [item for item in repo.fetch_news(limit=args.limit) if not item.get("sentiment")]
    if not items:
        logging.warning("감성 분석할 뉴스가 없습니다.")
        return
    ai = AIService(config)
    success = 0
    for index, item in enumerate(items, start=1):
        sentiment = ai.classify_sentiment(item)
        if sentiment:
            repo.update_sentiment(item["id"], sentiment)
            success += 1
            logging.info("[%d/%d] ID=%d 감성 분석 완료: %s", index, len(items), item["id"], sentiment)
        else:
            logging.warning("[%d/%d] ID=%d 감성 분석 실패", index, len(items), item["id"])
    logging.info("감성 분석 완료: %d건 성공", success)

def command_analyze(args: argparse.Namespace, config: dict[str, Any], repo: NewsRepository) -> None:
    """기간·카테고리 조건에 맞는 뉴스를 AI에게 종합 분석하게 합니다."""
    items = repo.fetch_news(args.category, args.date_from, args.date_to, limit=args.limit)
    if not items:
        logging.warning("분석할 뉴스가 없습니다. 먼저 fetch와 clean을 실행하세요.")
        return
    result = AIService(config).analyze(items)
    if not result:
        logging.error("AI 분석 결과가 저장되지 않았습니다.")
        return
    filters = {"category": args.category, "date_from": args.date_from, "date_to": args.date_to, "count": len(items)}
    insight_id = repo.save_insight(filters, result)
    print("\n=== AI 인사이트 분석 결과 ===\n")
    print(result)
    logging.info("분석 완료: ID=%d, 대상=%d건", insight_id, len(items))


def command_report(args: argparse.Namespace, config: dict[str, Any], repo: NewsRepository) -> None:
    """저장된 뉴스로 차트를 만들고 콘솔과 파일에 보고서를 냅니다."""
    items = repo.fetch_news(args.category, args.date_from, args.date_to)
    chart_paths = create_charts(items, project_path(config["storage"]["chart_dir"]))
    content = build_report(items, repo.latest_insight(), args.top_n)
    report_path = write_report(content, project_path(config["storage"]["report_dir"]), args.format, args.output)
    print(content)
    logging.info("보고서 저장: %s", report_path)
    logging.info("차트 생성: %s", ", ".join(str(path) for path in chart_paths))


def command_export(args: argparse.Namespace, config: dict[str, Any], repo: NewsRepository) -> None:
    """필터를 적용한 뉴스 목록을 파일로 꺼냅니다."""
    items = repo.fetch_news(args.category, args.date_from, args.date_to, args.status)
    file_format = "xlsx" if args.format == "excel" else args.format
    path = export_news(items, project_path(config["storage"]["export_dir"]), file_format)
    logging.info("%d건 내보내기 완료: %s", len(items), path)


def command_list(args: argparse.Namespace, repo: NewsRepository) -> None:
    """보너스: 뉴스 목록을 페이지 단위로 간단히 보여 줍니다."""
    items = repo.fetch_news(args.category, args.date_from, args.date_to, args.status, args.keyword, args.page_size, (args.page - 1) * args.page_size)
    if not items:
        print("조건에 맞는 뉴스가 없습니다.")
        return
    for item in items:
        status = "요약 완료" if item.get("summary") else "미요약"
        print(f"[{item['id']}] ({item['category']}, {status}) {item['title']}")


def command_show(args: argparse.Namespace, repo: NewsRepository) -> None:
    """보너스: 한 뉴스의 세부 내용을 읽기 좋게 출력합니다."""
    item = repo.get_news(args.id)
    if not item:
        print(f"ID {args.id}인 뉴스를 찾지 못했습니다.")
        return
    fields = [("제목", "title"), ("카테고리", "category"), ("출처", "source_name"), ("발행일", "published_at"), ("링크", "url"), ("본문", "content"), ("AI 요약", "summary")]
    for label, key in fields:
        print(f"\n[{label}]\n{item.get(key) or '-'}")


def build_parser() -> argparse.ArgumentParser:
    """사용자가 입력할 모든 명령어와 선택지를 정의합니다."""
    parser = argparse.ArgumentParser(description="AI 뉴스 트렌드 및 종합 분석 리포트")
    subparsers = parser.add_subparsers(dest="command", required=True)
    fetch = subparsers.add_parser("fetch", help="RSS 또는 크롤러로 원본 뉴스 수집")
    fetch.add_argument("--source", choices=["rss", "crawler", "all"], default="rss")
    fetch.add_argument("--limit", type=int, default=10)
    fetch.add_argument("--category")
    clean = subparsers.add_parser("clean", help="원본 뉴스 정제 및 중복 처리")
    clean.add_argument("--duplicate-policy", choices=["skip", "upsert"])
    summarize = subparsers.add_parser("summarize", help="AI 뉴스 요약")
    group = summarize.add_mutually_exclusive_group()
    group.add_argument("--all", action="store_true")
    group.add_argument("--id", type=int)
    group.add_argument("--unsummarized", action="store_true")
    summarize.add_argument("--limit", type=int, default=10)
    summarize.add_argument("--force", action="store_true", help="이미 요약된 뉴스도 다시 요약")
    sentiment = subparsers.add_parser("sentiment", help="보너스: AI 감성 분석")
    sentiment_group = sentiment.add_mutually_exclusive_group()
    sentiment_group.add_argument("--all", action="store_true")
    sentiment_group.add_argument("--id", type=int)
    sentiment_group.add_argument("--unsentiment", action="store_true")
    sentiment.add_argument("--limit", type=int, default=30)
    sentiment.add_argument("--force", action="store_true")
    analyze = subparsers.add_parser("analyze", help="AI 인사이트 종합 분석")
    analyze.add_argument("--category")
    analyze.add_argument("--date-from")
    analyze.add_argument("--date-to")
    analyze.add_argument("--limit", type=int, default=30)
    report = subparsers.add_parser("report", help="차트와 종합 보고서 생성")
    report.add_argument("--category")
    report.add_argument("--date-from")
    report.add_argument("--date-to")
    report.add_argument("--top-n", type=int, default=5)
    report.add_argument("--format", choices=["md", "txt"], default="md")
    report.add_argument("--output")
    export = subparsers.add_parser("export", help="뉴스 데이터 파일 내보내기")
    export.add_argument("--format", choices=["csv", "jsonl", "excel"], required=True)
    export.add_argument("--status", choices=["summarized", "unsummarized"])
    export.add_argument("--category")
    export.add_argument("--date-from")
    export.add_argument("--date-to")
    listing = subparsers.add_parser("list", help="보너스: 뉴스 목록 조회")
    listing.add_argument("--category")
    listing.add_argument("--date-from")
    listing.add_argument("--date-to")
    listing.add_argument("--status", choices=["summarized", "unsummarized"])
    listing.add_argument("--keyword")
    listing.add_argument("--page", type=int, default=1)
    listing.add_argument("--page-size", type=int, default=10)
    show = subparsers.add_parser("show", help="보너스: 뉴스 상세 조회")
    show.add_argument("id", type=int)
    return parser


def main() -> int:
    """명령어를 읽고 알맞은 기능으로 연결합니다."""
    args = build_parser().parse_args()
    config = load_config()
    prepare_directories(config)
    setup_logging()
    repo = NewsRepository(project_path(config["storage"]["database"]))
    actions = {
        "fetch": lambda: command_fetch(args, config, repo), "clean": lambda: command_clean(args, config, repo),
        "summarize": lambda: command_summarize(args, config, repo), "sentiment": lambda: command_sentiment(args, config, repo), "analyze": lambda: command_analyze(args, config, repo),
        "report": lambda: command_report(args, config, repo), "export": lambda: command_export(args, config, repo),
        "list": lambda: command_list(args, repo), "show": lambda: command_show(args, repo),
    }
    try:
        actions[args.command]()
        return 0
    except Exception as error:  # 예상하지 못한 오류도 로그에 남겨 원인을 찾기 쉽게 합니다.
        logging.exception("실행 중 예상하지 못한 오류: %s", error)
        return 1


if __name__ == "__main__":
    sys.exit(main())
