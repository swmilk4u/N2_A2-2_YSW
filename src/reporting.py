"""뉴스를 숫자와 차트, 읽을 수 있는 보고서로 바꿉니다."""

from __future__ import annotations

import csv
import json
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")  # 화면이 없는 환경에서도 PNG 파일을 만들기 위한 설정입니다.
import matplotlib.pyplot as plt
from openpyxl import Workbook


def _set_korean_font() -> None:
    """Windows와 Linux에서 가능한 한 한글이 깨지지 않게 글꼴을 고릅니다."""
    from matplotlib import font_manager
    candidates = ["Malgun Gothic", "AppleGothic", "NanumGothic"]
    installed = {font.name for font in font_manager.fontManager.ttflist}
    for font in candidates:
        if font in installed:
            plt.rcParams["font.family"] = font
            break
    plt.rcParams["axes.unicode_minus"] = False


def create_charts(news_items: list[dict[str, Any]], chart_dir: Path) -> list[Path]:
    """과제에서 요구한 두 종류의 차트를 PNG로 저장합니다."""
    chart_dir.mkdir(parents=True, exist_ok=True)
    _set_korean_font()
    category_counts = Counter(item["category"] for item in news_items)
    date_counts = Counter((item.get("published_at") or item["collected_at"])[:10] for item in news_items)
    paths = []

    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.bar(category_counts.keys() or ["데이터 없음"], category_counts.values() or [0], color="#2f6fed")
    ax.set_title("카테고리별 뉴스 수")
    ax.set_ylabel("뉴스 수")
    fig.tight_layout()
    category_path = chart_dir / "news_by_category.png"
    fig.savefig(category_path, dpi=150)
    plt.close(fig)
    paths.append(category_path)

    fig, ax = plt.subplots(figsize=(8, 4.5))
    ordered_dates = sorted(date_counts)
    ax.plot(ordered_dates or ["데이터 없음"], [date_counts[d] for d in ordered_dates] or [0], marker="o", color="#eb6f4a")
    ax.set_title("일자별 뉴스 수집 추이")
    ax.set_xlabel("날짜")
    ax.set_ylabel("뉴스 수")
    ax.tick_params(axis="x", rotation=30)
    fig.tight_layout()
    date_path = chart_dir / "news_by_date.png"
    fig.savefig(date_path, dpi=150)
    plt.close(fig)
    paths.append(date_path)

    sentiment_counts = Counter(item.get("sentiment") for item in news_items if item.get("sentiment"))
    labels = ["긍정", "부정", "중립"]
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.bar(labels, [sentiment_counts[label] for label in labels], color=["#3ba272", "#e76f51", "#6c757d"])
    ax.set_title("뉴스 감성 분포")
    ax.set_ylabel("뉴스 수")
    fig.tight_layout()
    sentiment_path = chart_dir / "news_by_sentiment.png"
    fig.savefig(sentiment_path, dpi=150)
    plt.close(fig)
    paths.append(sentiment_path)
    return paths


def build_report(news_items: list[dict[str, Any]], insight: dict[str, Any] | None, top_n: int) -> str:
    """품질 지표, TOP N, AI 인사이트를 한 문서로 조립합니다."""
    total = len(news_items)
    summarized = sum(1 for item in news_items if item.get("summary"))
    with_url = sum(1 for item in news_items if item.get("url"))
    categories = Counter(item["category"] for item in news_items)
    top_categories = categories.most_common(top_n)
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    lines = [
        "# AI 뉴스 트렌드 및 종합 분석 리포트",
        "",
        f"- 생성 시각: {now}",
        f"- 분석 대상 뉴스: {total}건",
        "",
        "## 데이터 품질 지표",
        "",
        f"- 요약 완료율: {(summarized / total * 100) if total else 0:.1f}% ({summarized}/{total})",
        f"- 기사 링크 보유율: {(with_url / total * 100) if total else 0:.1f}% ({with_url}/{total})",
        f"- 카테고리 입력률: {(sum(1 for item in news_items if item['category'] != '미분류') / total * 100) if total else 0:.1f}%",
        "",
        f"## TOP {top_n} 카테고리",
        "",
    ]
    if top_categories:
        lines.extend(f"- {name}: {count}건" for name, count in top_categories)
    else:
        lines.append("- 데이터 없음")
    lines.extend(["", "## AI 인사이트", ""])
    lines.append(insight["result"] if insight else "아직 저장된 AI 인사이트가 없습니다. `analyze` 명령을 먼저 실행하세요.")
    lines.extend(["", "## 생성 차트", "", "- `output/charts/news_by_category.png`", "- `output/charts/news_by_date.png`", "- `output/charts/news_by_sentiment.png`", ""])
    return "\n".join(lines)


def write_report(content: str, report_dir: Path, file_format: str, output: str | None) -> Path:
    """콘솔용 보고서를 Markdown 또는 TXT 파일로 저장합니다."""
    report_dir.mkdir(parents=True, exist_ok=True)
    path = Path(output) if output else report_dir / f"news_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.{file_format}"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


def export_news(news_items: list[dict[str, Any]], export_dir: Path, file_format: str) -> Path:
    """뉴스 목록을 CSV, JSONL, Excel 중 고른 파일 형식으로 내보냅니다."""
    export_dir.mkdir(parents=True, exist_ok=True)
    path = export_dir / f"news_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.{file_format}"
    columns = ["id", "title", "url", "content", "published_at", "source_name", "collection_method", "category", "summary", "sentiment", "collected_at"]
    if file_format == "jsonl":
        with path.open("w", encoding="utf-8") as file:
            for item in news_items:
                file.write(json.dumps(item, ensure_ascii=False) + "\n")
    elif file_format == "csv":
        with path.open("w", encoding="utf-8-sig", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=columns, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(news_items)
    elif file_format == "xlsx":
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "뉴스"
        sheet.append(columns)
        for item in news_items:
            sheet.append([item.get(column) for column in columns])
        workbook.save(path)
    else:
        raise ValueError(f"지원하지 않는 형식입니다: {file_format}")
    return path
