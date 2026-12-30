# -*- coding: utf-8 -*-
"""Configuration for W3. Defaults are offline-safe (stub Dify / simulated Bitable / capture reminders)."""
from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
W3_DIR = ROOT / "w3"
DEFAULT_DATA = ROOT / "05_模拟反馈数据集_v1.0.xlsx"


def read_env_file(path: Path) -> dict:
    values = {}
    if not path.exists():
        return values
    for raw in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        values[key.strip()] = value
    return values


@dataclass
class Settings:
    root: Path
    data_path: Path
    db_path: Path
    sim_bitable_path: Path
    reminder_capture_path: Path
    dify_mode: str
    dify_api_base: str
    dify_api_key: str
    dify_user: str
    dify_timeout: float
    bitable_mode: str
    feishu_app_id: str
    feishu_app_secret: str
    feishu_bitable_app_token: str
    feishu_bitable_table_id: str
    feishu_api_base: str
    feishu_timeout: float
    webhook_mode: str
    feishu_webhook_url: str
    feishu_webhook_secret: str


def _path(root: Path, value: str) -> Path:
    p = Path(value).expanduser()
    return p if p.is_absolute() else (root / p)


def load_settings(env_file: str | os.PathLike | None = None) -> Settings:
    path = Path(env_file) if env_file else W3_DIR / ".env"
    if not path.is_absolute():
        path = ROOT / path
    file_values = read_env_file(path)

    def get(key: str, default: str = "") -> str:
        if key in os.environ:
            return os.environ[key]
        return file_values.get(key, default)

    runtime = W3_DIR / "runtime"
    return Settings(
        root=ROOT,
        data_path=_path(ROOT, get("W3_DATA_PATH", str(DEFAULT_DATA))),
        db_path=_path(ROOT, get("W3_DB_PATH", str(runtime / "feedback_ops.sqlite3"))),
        sim_bitable_path=_path(ROOT, get("W3_SIM_BITABLE_PATH", str(runtime / "sim_feishu_bitable.json"))),
        reminder_capture_path=_path(ROOT, get("W3_REMINDER_CAPTURE_PATH", str(runtime / "reminders_capture.jsonl"))),
        dify_mode=get("W3_DIFY_MODE", "stub").strip().lower(),
        dify_api_base=get("DIFY_API_BASE", "https://api.dify.ai/v1").rstrip("/"),
        dify_api_key=get("DIFY_API_KEY", ""),
        dify_user=get("DIFY_USER", "feedback-pm-local"),
        dify_timeout=float(get("DIFY_TIMEOUT_SECONDS", "120")),
        bitable_mode=get("W3_BITABLE_MODE", "sim").strip().lower(),
        feishu_app_id=get("FEISHU_APP_ID", ""),
        feishu_app_secret=get("FEISHU_APP_SECRET", ""),
        feishu_bitable_app_token=get("FEISHU_BITABLE_APP_TOKEN", ""),
        feishu_bitable_table_id=get("FEISHU_BITABLE_TABLE_ID", ""),
        feishu_api_base=get("FEISHU_API_BASE", "https://open.feishu.cn/open-apis").rstrip("/"),
        feishu_timeout=float(get("FEISHU_TIMEOUT_SECONDS", "20")),
        webhook_mode=get("W3_WEBHOOK_MODE", "capture").strip().lower(),
        feishu_webhook_url=get("FEISHU_WEBHOOK_URL", ""),
        feishu_webhook_secret=get("FEISHU_WEBHOOK_SECRET", ""),
    )
