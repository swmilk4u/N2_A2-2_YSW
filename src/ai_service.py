"""Gemini API를 사용해 뉴스 요약과 종합 분석을 요청합니다."""

from __future__ import annotations

import logging
import os
from collections import Counter
from typing import Any

import requests


class AIService:
    """설정된 OpenAI 호환 Chat Completions API를 호출하는 도우미입니다."""

    def __init__(self, config: dict[str, Any]) -> None:
        self.config = config["ai"]
        self.api_key = os.getenv(self.config["api_key_env"])

    def _ask(self, prompt: str) -> str | None:
        """질문을 보내고 응답 텍스트만 반환합니다."""
        if not self.api_key:
            logging.error("%s 환경 변수가 없어 AI 요청을 건너뜁니다.", self.config["api_key_env"])
            return None
        try:
            response = requests.post(
                self.config["base_url"],
                headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
                json={
                    "model": self.config["model"],
                    "messages": [{"role": "user", "content": prompt}],
                },
                timeout=45,
            )
            response.raise_for_status()
            payload = response.json()
            choices = payload.get("choices", [])
            if choices:
                answer = choices[0].get("message", {}).get("content", "")
                if isinstance(answer, str) and answer.strip():
                    return answer.strip()
            logging.error("AI 응답에서 텍스트를 찾지 못했습니다.")
        except (requests.RequestException, ValueError) as error:
            logging.error("AI API 호출 실패: %s", error)
        return None

    def summarize(self, news: dict[str, Any]) -> str | None:
        """뉴스 한 건을 초등학생도 이해할 수 있게 3문장 이내로 요약합니다."""
        prompt = f"""다음 뉴스 기사를 3문장 이내로 정확하게 요약해 주세요.
어려운 말은 쉬운 말로 바꾸고, 기사에 없는 사실은 만들지 마세요.

제목: {news['title']}
본문: {news['content'][:8000]}"""
        return self._ask(prompt)

    def analyze(self, news_items: list[dict[str, Any]]) -> str | None:
        """여러 뉴스의 공통 흐름을 정해진 항목으로 분석합니다."""
        articles = "\n\n".join(
            f"[{item['id']}] {item['title']}\n{(item.get('summary') or item['content'])[:1200]}"
            for item in news_items
        )
        prompt = f"""아래 뉴스 묶음을 바탕으로 한국어 분석 보고서를 작성해 주세요.
반드시 다음 소제목을 포함하세요: 주요 트렌드, 핵심 키워드, 공통점과 차이점, 시사점.
각 항목은 짧은 글머리표로 쓰고, 뉴스에 없는 사실은 만들지 마세요.

뉴스:
{articles[:30000]}"""
        return self._ask(prompt)

    def classify_sentiment(self, news: dict[str, Any]) -> str | None:
        """기사의 전반적 어조를 긍정·부정·중립으로 분류합니다."""
        answer = self._ask(f"""다음 뉴스 기사의 전반적인 어조를 분류하세요.
반드시 긍정, 부정, 중립 중 하나만 한 단어로 답하세요.

제목: {news['title']}
본문: {news['content'][:4000]}""")
        if not answer:
            return None
        for label in ("긍정", "부정", "중립"):
            if label in answer:
                return label
        logging.warning("예상하지 못한 감성 분석 응답: %s", answer)
        return None
    @staticmethod
    def keyword_preview(news_items: list[dict[str, Any]], count: int = 8) -> list[str]:
        """AI 분석 실패 시 참고할 간단한 제목 단어 빈도입니다."""
        stop_words = {"뉴스", "대한", "위해", "에서", "으로", "있는", "한다", "있다", "것으로", "관련", "이번"}
        words = []
        for item in news_items:
            words.extend(
                word
                for word in item["title"].replace("·", " ").split()
                if len(word) > 1 and word not in stop_words
            )
        return [word for word, _ in Counter(words).most_common(count)]
