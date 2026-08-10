"""?ㅼ젙 ?뚯씪???쎄퀬, ?대뜑? 濡쒓렇瑜?以鍮꾪븯???꾩슦誘몄엯?덈떎."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from dotenv import load_dotenv


ROOT_DIR = Path(__file__).resolve().parent.parent


def load_config() -> dict[str, Any]:
    """?꾨줈?앺듃 猷⑦듃??config.json???쎌뒿?덈떎."""
    load_dotenv(ROOT_DIR / '.env')
    config_path = ROOT_DIR / 'config.json'
    with config_path.open("r", encoding="utf-8-sig") as file:
        return json.load(file)


def project_path(relative_path: str) -> Path:
    """?ㅼ젙???곹엺 ?곷? 寃쎈줈瑜??ㅼ젣 ?꾨줈?앺듃 寃쎈줈濡?諛붽퓠?덈떎."""
    return ROOT_DIR / relative_path


def prepare_directories(config: dict[str, Any]) -> None:
    """泥섏쓬 ?ㅽ뻾?대룄 ?꾩슂??????대뜑媛 ?먮룞?쇰줈 ?앷린寃??⑸땲??"""
    storage = config["storage"]
    for name in ("raw_dir", "clean_dir", "chart_dir", "report_dir", "export_dir"):
        project_path(storage[name]).mkdir(parents=True, exist_ok=True)
    project_path("logs").mkdir(exist_ok=True)


def setup_logging() -> None:
    """肄섏넄怨?logs/app.log??媛숈? ?ㅽ뻾 湲곕줉???④퉩?덈떎."""
    log_path = project_path("logs/app.log")
    logging.basicConfig(
        level=logging.INFO,
        format="[%(levelname)s] %(asctime)s - %(message)s",
        handlers=[logging.StreamHandler(), logging.FileHandler(log_path, encoding="utf-8-sig")],
    )

