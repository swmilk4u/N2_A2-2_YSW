"""원본 JSONL과 정제 뉴스 SQLite를 영구 보관합니다."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class NewsRepository:
    """뉴스와 AI 분석 결과를 SQLite 파일에 저장하는 작은 창고입니다."""

    def __init__(self, database_path: Path) -> None:
        self.database_path = database_path
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._create_tables()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        return connection

    def _create_tables(self) -> None:
        """프로그램을 처음 실행할 때 필요한 표를 만듭니다."""
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS news (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    url TEXT,
                    content TEXT NOT NULL,
                    published_at TEXT,
                    source_name TEXT,
                    collection_method TEXT,
                    category TEXT NOT NULL,
                    collected_at TEXT NOT NULL,
                    content_hash TEXT NOT NULL UNIQUE,
                    summary TEXT,
                    sentiment TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS insights (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    filters_json TEXT NOT NULL,
                    result TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )

    @staticmethod
    def _hash(item: dict[str, Any]) -> str:
        """같은 링크 또는 같은 제목·본문은 같은 지문(hash)을 갖게 합니다."""
        key = item.get("url") or f"{item['title']}|{item['content']}"
        return hashlib.sha256(key.encode("utf-8")).hexdigest()

    def save_raw(self, raw_dir: Path, items: list[dict[str, Any]]) -> Path:
        """수집 직후의 원본은 날짜별 JSONL 파일에 그대로 남깁니다."""
        raw_dir.mkdir(parents=True, exist_ok=True)
        path = raw_dir / f"raw_{datetime.now().strftime('%Y%m%d')}.jsonl"
        with path.open("a", encoding="utf-8") as file:
            for item in items:
                file.write(json.dumps(item, ensure_ascii=False) + "\n")
        return path

    def upsert_news(self, item: dict[str, Any], policy: str) -> str:
        """중복이면 skip, 아니면 새로 저장하거나 upsert로 갱신합니다."""
        now = datetime.now(timezone.utc).isoformat()
        content_hash = self._hash(item)
        values = (
            item["title"], item.get("url"), item["content"], item.get("published_at"),
            item.get("source_name"), item.get("collection_method"), item["category"],
            item["collected_at"], content_hash, now, now,
        )
        with self._connect() as conn:
            exists = conn.execute("SELECT id FROM news WHERE content_hash = ?", (content_hash,)).fetchone()
            if exists and policy == "skip":
                return "skipped"
            if exists:
                conn.execute(
                    """UPDATE news SET title=?, url=?, content=?, published_at=?, source_name=?,
                    collection_method=?, category=?, collected_at=?, updated_at=? WHERE content_hash=?""",
                    (*values[:8], now, content_hash),
                )
                return "updated"
            conn.execute(
                """INSERT INTO news (title, url, content, published_at, source_name, collection_method,
                category, collected_at, content_hash, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                values,
            )
            return "inserted"

    def fetch_news(
        self,
        category: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
        status: str | None = None,
        keyword: str | None = None,
        limit: int | None = None,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        """필요한 조건에 맞는 뉴스만 골라 반환합니다."""
        clauses, params = [], []
        if category:
            clauses.append("category = ?")
            params.append(category)
        if date_from:
            clauses.append("date(COALESCE(published_at, collected_at)) >= date(?)")
            params.append(date_from)
        if date_to:
            clauses.append("date(COALESCE(published_at, collected_at)) <= date(?)")
            params.append(date_to)
        if status == "summarized":
            clauses.append("summary IS NOT NULL")
        elif status == "unsummarized":
            clauses.append("summary IS NULL")
        if keyword:
            clauses.append("(title LIKE ? OR content LIKE ?)")
            params.extend([f"%{keyword}%", f"%{keyword}%"])
        query = "SELECT * FROM news"
        if clauses:
            query += " WHERE " + " AND ".join(clauses)
        query += " ORDER BY COALESCE(published_at, collected_at) DESC"
        if limit is not None:
            query += " LIMIT ? OFFSET ?"
            params.extend([limit, offset])
        with self._connect() as conn:
            return [dict(row) for row in conn.execute(query, params).fetchall()]

    def get_news(self, news_id: int) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM news WHERE id = ?", (news_id,)).fetchone()
        return dict(row) if row else None

    def update_summary(self, news_id: int, summary: str) -> None:
        with self._connect() as conn:
            conn.execute("UPDATE news SET summary=?, updated_at=? WHERE id=?", (summary, datetime.now(timezone.utc).isoformat(), news_id))

    def update_sentiment(self, news_id: int, sentiment: str) -> None:
        """AI가 분류한 감성을 저장합니다."""
        with self._connect() as conn:
            conn.execute("UPDATE news SET sentiment=?, updated_at=? WHERE id=?", (sentiment, datetime.now(timezone.utc).isoformat(), news_id))
    def save_insight(self, filters: dict[str, Any], result: str) -> int:
        with self._connect() as conn:
            cursor = conn.execute(
                "INSERT INTO insights (filters_json, result, created_at) VALUES (?, ?, ?)",
                (json.dumps(filters, ensure_ascii=False), result, datetime.now(timezone.utc).isoformat()),
            )
            return int(cursor.lastrowid)

    def latest_insight(self) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM insights ORDER BY id DESC LIMIT 1").fetchone()
        return dict(row) if row else None
