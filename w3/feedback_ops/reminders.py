# -*- coding: utf-8 -*-
"""Slot-based reminders: 09:30 / 17:30, one digest per slot, skip handled items."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import re
import time
from collections import Counter
from pathlib import Path

from . import taxonomy
from .timeutil import slot_label, utc_iso


class ReminderError(RuntimeError):
    pass


class CaptureNotifier:
    """Offline stand-in: records the message instead of calling a webhook."""
    name = "capture"

    def __init__(self, path: str | Path | None = None):
        self.path = Path(path) if path else None
        self.messages: list[str] = []

    def send(self, text: str):
        self.messages.append(text)
        if self.path:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as f:
                f.write(json.dumps({"text": text}, ensure_ascii=False) + "\n")
        return {"code": 0}


class FeishuWebhookNotifier:
    name = "feishu-webhook"

    def __init__(self, url: str, secret: str = "", timeout: float = 20, session=None):
        if not url:
            raise ReminderError("FEISHU_WEBHOOK_URL 未配置")
        self.url = url
        self.secret = secret
        self.timeout = timeout
        if session is None:
            import requests
            session = requests.Session()
        self.session = session

    def send(self, text: str):
        payload = {"msg_type": "text", "content": {"text": text}}
        if self.secret:
            timestamp = str(int(time.time()))
            # Feishu custom-bot sample: key = timestamp + "\n" + secret, empty message, HmacSHA256, base64.
            string_to_sign = timestamp + "\n" + self.secret
            hmac_code = hmac.new(string_to_sign.encode("utf-8"), digestmod=hashlib.sha256).digest()
            payload["timestamp"] = timestamp
            payload["sign"] = base64.b64encode(hmac_code).decode("utf-8")
        try:
            resp = self.session.request("POST", self.url, json=payload, timeout=self.timeout)
        except Exception as e:
            raise ReminderError("飞书 webhook 请求异常: %s: %s" % (type(e).__name__, e)) from e
        if resp.status_code >= 400:
            raise ReminderError("飞书 webhook HTTP %s" % resp.status_code)
        try:
            data = resp.json()
        except Exception as e:
            raise ReminderError("飞书 webhook 返回非 JSON: %s" % e) from e
        code = data.get("code", data.get("StatusCode", 0))
        if code not in (0, None):
            raise ReminderError("飞书 webhook 返回失败: %s" % json.dumps(data, ensure_ascii=False)[:500])
        return data


def build_reminder_message(rows: list[dict], slot_dt, display_limit: int = 8) -> str:
    total = len(rows)
    counts = Counter(r["process_status"] for r in rows)
    high = sum(1 for r in rows if r["final_refund_risk"] == "高")
    lines = [
        "【反馈待办提醒 · %s】" % slot_label(slot_dt),
        "当前待办 %d 条（待处理 %d / 处理中 %d），其中高风险 %d 条。" % (
            total, counts.get("待处理", 0), counts.get("处理中", 0), high),
    ]
    if rows:
        lines.append("优先查看（高风险优先）：")
    for i, row in enumerate(rows[:display_limit], 1):
        g = taxonomy.GROUPS.get(row.get("final_group_id") or "", {})
        gtitle = g.get("title") or row.get("final_group_id") or ""
        snippet = re.sub(r"\s+", " ", row.get("raw_text") or "").strip()
        if len(snippet) > 32:
            snippet = snippet[:31] + "…"
        lines.append("%d. [%s] %s｜%s｜%s %s｜%s｜%s" % (
            i, row["final_refund_risk"], row["feedback_uid"], row["final_problem_type"],
            row["final_group_id"], gtitle, row["review_status"], snippet))
    if total > display_limit:
        lines.append("……其余 %d 条见飞书多维表格「反馈待办」。" % (total - display_limit))
    lines.append("仅提醒未处理（待处理/处理中）；已标记「已处理」的不再推送。")
    return "\n".join(lines)


def remind_due(store, notifier, slot_dt, now_dt, *, dry_run: bool = False,
               display_limit: int = 8, max_retries: int = 2) -> dict:
    slot_key = utc_iso(slot_dt)
    rows = store.reminder_candidates(slot_key)
    result = {
        "slot": slot_label(slot_dt), "slot_key": slot_key, "candidate_count": len(rows),
        "high_risk_count": sum(1 for r in rows if r["final_refund_risk"] == "高"),
        "sent": False, "dry_run": dry_run, "uids": [r["feedback_uid"] for r in rows], "text": "",
    }
    if not rows:
        return result
    text = build_reminder_message(rows, slot_dt, display_limit)
    result["text"] = text
    if dry_run:
        return result
    last_error = None
    for attempt in range(max_retries + 1):
        try:
            notifier.send(text)
            last_error = None
            break
        except Exception as e:
            last_error = e
    if last_error is not None:
        raise ReminderError("提醒发送失败（已尝试 %d 次）: %s" % (max_retries + 1, last_error)) from last_error
    store.mark_reminded([r["feedback_uid"] for r in rows], slot_key=slot_key, now_iso=utc_iso(now_dt),
                        channel=getattr(notifier, "name", "unknown"))
    result["sent"] = True
    return result
