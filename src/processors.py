"""수집한 원본을 읽기 좋고 비교하기 쉬운 데이터로 정리합니다."""

from __future__ import annotations

import re
from datetime import datetime
from email.utils import parsedate_to_datetime
from typing import Any


def _normalize_text(value: str | None) -> str:
    """줄바꿈과 여러 칸의 공백을 한 칸으로 정리합니다."""
    return re.sub(r"\s+", " ", value or "").strip()


def _normalize_date(value: str | None) -> str | None:
    """여러 날짜 표현을 SQLite가 이해하기 쉬운 ISO 형식으로 바꿉니다."""
    if not value:
        return None
    try:
        return parsedate_to_datetime(value).isoformat()
    except (TypeError, ValueError):
        pass
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).isoformat()
    except ValueError:
        return None


def clean_item(raw: dict[str, Any]) -> dict[str, Any] | None:
    """필수 값이 없으면 버리고, 있으면 깨끗한 뉴스 한 건을 만듭니다."""
    title = _normalize_text(raw.get("title"))
    content = _normalize_text(raw.get("content"))

    # RSS 요약만 있는 경우에도 제목을 함께 넣어 최소 본문을 만듭니다.
    if not content and title:
        content = title
    if not title or not content:
        return None
    return {
        "title": title,
        "url": _normalize_text(raw.get("url")),
        "content": content,
        "published_at": _normalize_date(raw.get("published_at")),
        "source_name": _normalize_text(raw.get("source_name")) or "알 수 없음",
        "collection_method": raw.get("collection_method") or "unknown",
        "category": _normalize_text(raw.get("category")) or "미분류",
        "collected_at": raw.get("collected_at") or datetime.now().isoformat(),
    }
