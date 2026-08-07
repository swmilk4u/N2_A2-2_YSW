"""RSS와 웹 페이지에서 뉴스 원본 데이터를 가져옵니다."""

from __future__ import annotations

import logging
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup


def _request(url: str, config: dict[str, Any]) -> requests.Response:
    """모든 HTTP 요청에 같은 시간 제한과 User-Agent를 적용합니다."""
    news_config = config["news"]
    return requests.get(
        url,
        headers={"User-Agent": news_config["user_agent"]},
        timeout=news_config["request_timeout"],
    )


def _make_raw_item(
    title: str,
    url: str,
    content: str,
    published_at: str | None,
    source_name: str,
    method: str,
    category: str | None = None,
) -> dict[str, Any]:
    """두 수집 방법이 같은 모양의 데이터를 만들도록 맞춥니다."""
    return {
        "title": title.strip(),
        "url": url.strip(),
        "content": content.strip(),
        "published_at": published_at,
        "source_name": source_name,
        "collection_method": method,
        "category": category or "미분류",
        "collected_at": datetime.now(timezone.utc).isoformat(),
    }


def fetch_rss(config: dict[str, Any], limit: int, category: str | None) -> list[dict[str, Any]]:
    """RSS XML 문서에서 제목, 링크, 요약, 발행일을 읽습니다."""
    url = config["news"]["rss_url"]
    try:
        response = _request(url, config)
        response.raise_for_status()
        root = ET.fromstring(response.content)
    except (requests.RequestException, ET.ParseError) as error:
        logging.error("RSS 수집 실패: %s", error)
        return []

    items: list[dict[str, Any]] = []
    channel_title = root.findtext("./channel/title", default="RSS")
    for item in root.findall("./channel/item")[:limit]:
        published = item.findtext("pubDate")
        if published:
            try:
                published = parsedate_to_datetime(published).isoformat()
            except (TypeError, ValueError):
                pass
        items.append(
            _make_raw_item(
                item.findtext("title", default=""),
                item.findtext("link", default=""),
                item.findtext("description", default=""),
                published,
                channel_title,
                "rss",
                category,
            )
        )
    logging.info("RSS에서 %d건을 읽었습니다.", len(items))
    return items


def _article_text(url: str, config: dict[str, Any]) -> str:
    """기사 페이지의 문단을 합쳐 본문을 만듭니다."""
    try:
        response = _request(url, config)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")
        paragraphs = [p.get_text(" ", strip=True) for p in soup.select("article p, #articleBodyContents p, .article p")]
        return " ".join(text for text in paragraphs if len(text) > 20)
    except requests.RequestException as error:
        logging.warning("기사 본문을 읽지 못했습니다 (%s): %s", url, error)
        return ""


def fetch_crawler(config: dict[str, Any], limit: int, category: str | None) -> list[dict[str, Any]]:
    """목록 페이지의 기사 링크를 찾아 각 기사 본문을 가져옵니다.

    사이트마다 HTML 구조가 다르므로 필요하면 이 함수의 CSS 선택자를 조정합니다.
    """
    list_url = config["news"]["crawler_url"]
    try:
        response = _request(list_url, config)
        response.raise_for_status()
    except requests.RequestException as error:
        logging.error("크롤링 목록 요청 실패: %s", error)
        return []

    soup = BeautifulSoup(response.text, "html.parser")
    found: list[tuple[str, str]] = []
    seen_urls: set[str] = set()
    for link in soup.select("article a[href], .news-list a[href], h2 a[href], h3 a[href]"):
        title = link.get_text(" ", strip=True)
        article_url = urljoin(list_url, link.get("href", ""))
        if len(title) >= 8 and article_url.startswith("http") and article_url not in seen_urls:
            found.append((title, article_url))
            seen_urls.add(article_url)
        if len(found) >= limit:
            break

    results: list[dict[str, Any]] = []
    delay = config["news"]["request_delay_seconds"]
    for index, (title, article_url) in enumerate(found, start=1):
        content = _article_text(article_url, config)
        results.append(
            _make_raw_item(title, article_url, content, None, "웹 크롤러", "crawler", category)
        )
        if index < len(found):
            time.sleep(delay)
    logging.info("크롤러에서 %d건을 읽었습니다.", len(results))
    return results
