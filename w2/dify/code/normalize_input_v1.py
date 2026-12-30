# -*- coding: utf-8 -*-
"""Dify 代码节点：清洗输入并做轻量输入校验。"""

ALLOWED_CHANNELS = ["应用商店评论", "客服工单", "社群问卷", "销售/客户成功"]
MAX_TEXT_LEN = 5000


def main(feedback_uid: str, channel: str, raw_text: str) -> dict:
    uid = str(feedback_uid or "").strip()
    chan = str(channel or "").strip()
    text = str(raw_text or "").replace("\ufeff", "").strip()
    issues = []
    if not uid:
        issues.append("feedback_uid 为空")
    if chan not in ALLOWED_CHANNELS:
        issues.append("channel 不在允许取值内")
    if not text:
        issues.append("raw_text 去空白后为空")
    if len(text) > MAX_TEXT_LEN:
        issues.append("raw_text 超过 %d 字符" % MAX_TEXT_LEN)
    return {
        "clean_text": text,
        "input_ok": "true" if not issues else "false",
        "input_issue": "；".join(issues),
    }
