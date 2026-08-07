"""설정 파일을 읽고, 폴더와 로그를 준비하는 도우미입니다."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any


ROOT_DIR = Path(__file__).resolve().parent.parent


def load_config() -> dict[str, Any]:
    """프로젝트 루트의 config.json을 읽습니다."""
    config_path = ROOT_DIR / "config.json"
    with config_path.open("r", encoding="utf-8-sig") as file:
        return json.load(file)


def project_path(relative_path: str) -> Path:
    """설정에 적힌 상대 경로를 실제 프로젝트 경로로 바꿉니다."""
    return ROOT_DIR / relative_path


def prepare_directories(config: dict[str, Any]) -> None:
    """처음 실행해도 필요한 저장 폴더가 자동으로 생기게 합니다."""
    storage = config["storage"]
    for name in ("raw_dir", "clean_dir", "chart_dir", "report_dir", "export_dir"):
        project_path(storage[name]).mkdir(parents=True, exist_ok=True)
    project_path("logs").mkdir(exist_ok=True)


def setup_logging() -> None:
    """콘솔과 logs/app.log에 같은 실행 기록을 남깁니다."""
    log_path = project_path("logs/app.log")
    logging.basicConfig(
        level=logging.INFO,
        format="[%(levelname)s] %(asctime)s - %(message)s",
        handlers=[logging.StreamHandler(), logging.FileHandler(log_path, encoding="utf-8-sig")],
    )
