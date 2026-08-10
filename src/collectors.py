"""RSS와 웹 페이지에서 뉴스 원본 데이터를 가져옵니다."""

from __future__ import annotations

import logging
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any
from urllib.parse import parse_qs, urljoin, urlparse

import requests
from bs4 import BeautifulSoup


def _request(url: str, config: dict[str, Any]) -> requests.Response:
    """모든 HTTP 요청에 시간 제한과 User-Agent를 적용합니다."""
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
    source_url: str | None,
    method: str,
    category: str | None = None,
) -> dict[str, Any]:
    """두 수집 방법이 공통 raw 데이터 구조를 반환하도록 만듭니다."""
    return {
        "title": title.strip(),
        "url": url.strip(),
        "content": content.strip(),
        "published_at": published_at,
        "source_name": source_name.strip(),
        "source_url": source_url or "",
        "collection_method": method,
        "category": category or "미분류",
        "collected_at": datetime.now(timezone.utc).isoformat(),
    }


def fetch_rss(config: dict[str, Any], limit: int, category: str | None) -> list[dict[str, Any]]:
    """공개 Google News RSS에서 기사 원본 메타데이터와 요약을 읽습니다."""
    feed_url = config["news"]["rss_url"]
    try:
        response = _request(feed_url, config)
        response.raise_for_status()
        root = ET.fromstring(response.content)
    except (requests.RequestException, ET.ParseError) as error:
        logging.error("RSS 수집 실패: %s", error)
        return []

    items: list[dict[str, Any]] = []
    channel_title = root.findtext("./channel/title", default="RSS")
    for entry in root.findall("./channel/item")[:limit]:
        published_at = entry.findtext("pubDate")
        if published_at:
            try:
                published_at = parsedate_to_datetime(published_at).isoformat()
            except (TypeError, ValueError):
                pass

        source = entry.find("source")
        source_name = source.text.strip() if source is not None and source.text else channel_title
        source_url = source.get("url") if source is not None else feed_url
        items.append(
            _make_raw_item(
                title=entry.findtext("title", default=""),
                url=entry.findtext("link", default=""),
                content=entry.findtext("description", default=""),
                published_at=published_at,
                source_name=source_name,
                source_url=source_url,
                method="rss",
                category=category,
            )
        )
    logging.info("RSS에서 %d건을 읽었습니다.", len(items))
    return items


def _article_text(url: str, config: dict[str, Any]) -> str:
    """BeautifulSoup으로 기사 페이지의 문단을 합쳐 본문을 만듭니다."""
    try:
        response = _request(url, config)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")
        paragraphs = [
            paragraph.get_text(" ", strip=True)
            for paragraph in soup.select("article p, #articleBodyContents p, .article p")
        ]
        return " ".join(text for text in paragraphs if len(text) > 20)
    except requests.RequestException as error:
        logging.warning("기사 본문을 읽지 못했습니다 (%s): %s", url, error)
        return ""


def _category_from_article_url(article_url: str) -> str:
    """연합뉴스 기사 URL의 section 값을 사람이 읽는 카테고리로 바꿉니다."""
    section = parse_qs(urlparse(article_url).query).get("section", [""])[0].split("/")[0]
    labels = {
        "politics": "정치",
        "economy": "경제",
        "society": "사회",
        "international": "국제",
        "industry": "산업",
        "culture": "문화",
        "sports": "스포츠",
        "disaster": "재난",
    }
    return labels.get(section, "미분류")


def fetch_crawler(config: dict[str, Any], limit: int, category: str | None) -> list[dict[str, Any]]:
    """BeautifulSoup으로 뉴스 목록·기사 페이지를 크롤링합니다."""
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
    for link in soup.select('a[href*="/view/"]'):
        title = link.get_text(" ", strip=True)
        article_url = urljoin(list_url, link.get("href", ""))
        if len(title) >= 8 and article_url.startswith("http") and article_url not in seen_urls:
            found.append((title, article_url))
            seen_urls.add(article_url)
        if len(found) >= limit:
            break

    results: list[dict[str, Any]] = []
    delay = config["news"]["request_delay_seconds"]
    source_name = urlparse(list_url).netloc
    for index, (title, article_url) in enumerate(found, start=1):
        results.append(
            _make_raw_item(
                title=title,
                url=article_url,
                content=_article_text(article_url, config),
                published_at=None,
                source_name=source_name,
                source_url=list_url,
                method="crawler",
                category=category or _category_from_article_url(article_url),
            )
        )
        if index < len(found):
            time.sleep(delay)
    logging.info("BeautifulSoup 크롤러에서 %d건을 읽었습니다.", len(results))
    return results
