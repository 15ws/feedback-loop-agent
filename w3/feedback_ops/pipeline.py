# -*- coding: utf-8 -*-
"""W3 orchestration: load feedback -> Dify -> independent validation -> SQLite upsert -> Bitable."""
from __future__ import annotations

from collections import Counter
from datetime import datetime
import json
import re
import secrets
from pathlib import Path

from openpyxl import load_workbook

from . import taxonomy
from .bitable import bitable_fields, fields_match
from .timeutil import parse_time, utc_iso

PROCESS_STATUSES = ("待处理", "处理中", "已处理")
REVIEW_STATUSES = ("待复核", "已确认", "已修改")
REQUIRED_AI_FIELDS = ["problem_type", "refund_risk", "owner_team", "group_id",
                      "confidence", "evidence_quote", "needs_human_review", "review_reasons"]
_UNSET = object()


class ValidationProblem(Exception):
    def __init__(self, kind: str, detail: str, payload=None):
        super().__init__(detail)
        self.kind = kind
        self.detail = detail
        self.payload = payload


def _now_dt(value) -> datetime:
    if isinstance(value, datetime):
        return value
    return parse_time(value)


def load_dataset_items(path: str | Path, sheet: str = "评测集_120") -> list[dict]:
    wb = load_workbook(str(path), read_only=True, data_only=True)
    try:
        ws = wb[sheet]
        headers = [str(c.value).splitlines()[0].strip() if c.value is not None else "" for c in ws[1]]
        idx = {h: i for i, h in enumerate(headers)}
        needed = ["feedback_uid", "channel", "collected_at", "raw_text"]
        missing = [n for n in needed if n not in idx]
        if missing:
            raise ValueError("数据表缺少列: " + ", ".join(missing))
        items = []
        for values in ws.iter_rows(min_row=2, values_only=True):
            uid = str(values[idx["feedback_uid"]] or "").strip()
            if not uid:
                continue
            collected = values[idx["collected_at"]]
            if isinstance(collected, datetime):
                collected = collected.strftime("%Y-%m-%d %H:%M")
            else:
                collected = str(collected or "").strip()
            items.append({
                "feedback_uid": uid,
                "channel": str(values[idx["channel"]] or "").strip(),
                "collected_at": collected,
                "raw_text": str(values[idx["raw_text"]] or ""),
            })
        return items
    finally:
        wb.close()


def validate_source_item(item: dict) -> dict:
    uid = str(item.get("feedback_uid") or "").strip()
    channel = str(item.get("channel") or "").strip()
    raw = str(item.get("raw_text") or "").strip()
    problems = []
    if not uid:
        problems.append("feedback_uid 为空")
    if channel not in taxonomy.CHANNEL_NAMES:
        problems.append("渠道不在合法枚举: %r" % channel)
    if not raw:
        problems.append("原文为空")
    if problems:
        raise ValidationProblem("source_invalid", "；".join(problems), {"item": item})
    return {"feedback_uid": uid, "channel": channel,
            "collected_at": str(item.get("collected_at") or "").strip(), "raw_text": raw}


def _compact_ws(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip())


def validate_ai_output(outputs, raw_text: str, store, expected_uid: str | None = None) -> dict:
    """Independent Python gate on top of the Dify parser; does not trust the model output."""
    if not isinstance(outputs, dict):
        raise ValidationProblem("model_output", "Dify 输出不是 dict", {"outputs": str(outputs)[:500]})
    status = outputs.get("parse_status")
    if status != "ok":
        detail = outputs.get("validation_errors") or outputs.get("review_reasons") or ("Dify parse_status=%r" % status)
        if isinstance(detail, list):
            detail = "；".join(map(str, detail))
        raise ValidationProblem("model_output", str(detail), outputs)
    raw_json = outputs.get("result_json")
    if isinstance(raw_json, str):
        try:
            data = json.loads(raw_json)
        except Exception as e:
            raise ValidationProblem("validation", "result_json 不是合法 JSON: %s" % e, outputs)
    elif isinstance(raw_json, dict):
        data = dict(raw_json)
    else:
        raise ValidationProblem("validation", "缺少 result_json", outputs)
    if not isinstance(data, dict):
        raise ValidationProblem("validation", "result_json 不是对像", {"result_json": str(raw_json)[:500]})
    missing = [k for k in REQUIRED_AI_FIELDS if k not in data]
    if missing:
        raise ValidationProblem("validation", "缺少必填字段：" + "、".join(missing), outputs)
    problems = []
    if data["problem_type"] not in taxonomy.TYPE_NAMES:
        problems.append("problem_type 不在枚举")
    if data["refund_risk"] not in taxonomy.RISK_NAMES:
        problems.append("refund_risk 不在枚举")
    if data["owner_team"] not in taxonomy.OWNER_NAMES:
        problems.append("owner_team 不在枚举")
    conf = data["confidence"]
    if isinstance(conf, bool) or not isinstance(conf, (int, float)) or not (0 <= float(conf) <= 1):
        problems.append("confidence 必须是 0~1 数字")
    if not isinstance(data["evidence_quote"], str):
        problems.append("evidence_quote 必须是字符串")
    if not isinstance(data["needs_human_review"], bool):
        problems.append("needs_human_review 必须是布尔值")
    reasons_in = data["review_reasons"]
    if not isinstance(reasons_in, list) or any(not isinstance(x, str) for x in reasons_in):
        problems.append("review_reasons 必须是字符串数组")
    if problems:
        raise ValidationProblem("validation", "；".join(problems), outputs)
    if expected_uid and data.get("feedback_uid") and data.get("feedback_uid") != expected_uid:
        raise ValidationProblem("validation", "result_json feedback_uid 与输入不一致", outputs)
    gid = data["group_id"]
    g = store.get_group(gid)
    if g is None or not g["active"]:
        raise ValidationProblem("invalid_group", "无效组号：%s 不在有效问题组字典内（不存在或已停用）" % gid,
                                {"group_id": gid, "outputs": outputs})
    problem_type = data["problem_type"]
    risk = data["refund_risk"]
    owner = data["owner_team"]
    conf = float(conf)
    quote = data["evidence_quote"].strip()
    verified = bool(quote) and (_compact_ws(quote) in _compact_ws(raw_text))
    reasons = []

    def add_reason(text):
        text = str(text).strip()
        if text and text not in reasons:
            reasons.append(text)

    for r in reasons_in:
        add_reason(r)
    if data["needs_human_review"]:
        add_reason("模型标记需人工复核")
    if risk == "高":
        add_reason("高风险退款必须先人工复核")
    if conf < 0.70:
        add_reason("模型置信度 %.2f 低于 0.70" % conf)
    if owner == "待确认":
        add_reason("责任团队为待确认，等待人工分派")
    if not verified:
        add_reason("证据引文未能在原文中核验")
    if g["problem_type"] != problem_type:
        add_reason("问题组主类型与问题类型不一致，需人工复核")
    if g["owner_team"] != owner:
        add_reason("问题组主团队与责任团队不一致，需人工复核")
    return {
        "problem_type": problem_type, "refund_risk": risk, "owner_team": owner,
        "group_id": gid, "group_title": g["title"], "confidence": conf,
        "evidence_quote": quote, "evidence_verified": verified,
        "needs_human_review": bool(reasons), "review_reasons": reasons,
    }


def new_run_id(now_dt: datetime) -> str:
    stamp = utc_iso(now_dt).replace("-", "").replace(":", "").replace("T", "T").replace("Z", "Z")
    return "RUN-%s-%s" % (stamp.replace("T", "-").rstrip("Z"), secrets.token_hex(2))


def sync_to_bitable(store, bitable, *, now_iso: str, max_write_retries: int = 2,
                    only_uids=None, run_id: str | None = None) -> dict:
    counters = {"created": 0, "updated": 0, "unchanged": 0, "failed": 0}
    if bitable is None:
        return counters
    rows = [r for r in store.list_feedback()
            if (r.get("final_owner_team") not in (None, "", "待确认"))
            and (only_uids is None or r["feedback_uid"] in set(only_uids))]
    if not rows:
        return counters
    index = bitable.load_index()
    for row in rows:
        uid = row["feedback_uid"]
        desired = bitable_fields(row)
        existing = index.get(uid)
        attempts = 0
        last_error = None
        action = None
        record_id = None
        for attempt in range(max_write_retries + 1):
            attempts = attempt + 1
            try:
                if existing is None:
                    record_id = bitable.create(desired)
                    index[uid] = {"record_id": record_id, "fields": dict(desired)}
                    action = "created"
                else:
                    record_id = existing["record_id"]
                    if fields_match(existing.get("fields", {}), desired):
                        action = "unchanged"
                    else:
                        record_id = bitable.update(record_id, desired) or record_id
                        existing["fields"] = dict(desired)
                        action = "updated"
                last_error = None
                break
            except Exception as e:  # per-row retry; one failed row must not stop others
                last_error = e
                if attempt < max_write_retries:
                    continue
                break
        if last_error is not None:
            counters["failed"] += 1
            store.record_exception(
                feedback_uid=uid, kind="write_failed", stage="feishu",
                detail="飞书写回重试 %d 次后失败：%s: %s" % (attempts, type(last_error).__name__, last_error),
                payload={"feedback_uid": uid, "error": str(last_error)}, attempts=attempts,
                run_id=run_id, now_iso=now_iso,
            )
            continue
        store.set_bitable_record_id(uid, record_id)
        store.resolve_exceptions(uid, kinds=("write_failed",), now_iso=now_iso)
        counters[action] += 1
    return counters


def run_pipeline(store, predictor, items: list[dict], *, now_dt, run_id: str | None = None,
                 max_model_retries: int = 2, bitable=None, max_write_retries: int = 2) -> dict:
    now_dt = _now_dt(now_dt)
    now_iso = utc_iso(now_dt)
    run_id = run_id or new_run_id(now_dt)
    predictor_name = getattr(predictor, "name", type(predictor).__name__)
    report = {
        "run_id": run_id, "started_at": now_iso, "predictor": predictor_name,
        "source_count": len(items), "processed": 0, "accepted": 0,
        "inserted": 0, "unchanged": 0, "ai_refreshed": 0, "failed": 0, "unassigned": 0,
        "failure_kinds": {}, "bitable": None, "summary": None, "finished_at": None,
    }
    for raw_item in items:
        report["processed"] += 1
        try:
            item = validate_source_item(raw_item)
        except ValidationProblem as e:
            report["failed"] += 1
            report["failure_kinds"][e.kind] = report["failure_kinds"].get(e.kind, 0) + 1
            store.record_exception(feedback_uid=str(raw_item.get("feedback_uid") or "") or None,
                                   kind=e.kind, stage="source", detail=e.detail, payload=e.payload,
                                   attempts=1, run_id=run_id, now_iso=now_iso)
            continue
        uid = item["feedback_uid"]
        last_error = None
        attempts = 0
        for attempt in range(max_model_retries + 1):
            attempts = attempt + 1
            try:
                outputs = predictor.run_workflow({
                    "feedback_uid": uid, "channel": item["channel"], "raw_text": item["raw_text"]})
                ai = validate_ai_output(outputs, item["raw_text"], store, expected_uid=uid)
                last_error = None
                break
            except ValidationProblem as e:
                last_error = e
                if e.kind in ("model_output", "validation") and attempt < max_model_retries:
                    continue
                break
            except Exception as e:
                last_error = ValidationProblem("model_error", "%s: %s" % (type(e).__name__, e), {"error": str(e)})
                if attempt < max_model_retries:
                    continue
                break
        if last_error is not None:
            report["failed"] += 1
            report["failure_kinds"][last_error.kind] = report["failure_kinds"].get(last_error.kind, 0) + 1
            payload = last_error.payload if isinstance(last_error.payload, dict) else {"detail": last_error.detail}
            store.record_exception(
                feedback_uid=uid, kind=last_error.kind, stage="dify",
                detail="尝试 %d 次失败：%s" % (attempts, last_error.detail),
                payload=payload, attempts=attempts, run_id=run_id, now_iso=now_iso,
            )
            continue
        outcome = store.upsert_ai_result(item, ai, now_iso=now_iso, run_id=run_id)
        report["accepted"] += 1
        report[outcome["action"]] += 1
        if ai["owner_team"] == "待确认":
            store.resolve_exceptions(uid, kinds=("model_error", "model_output", "validation", "invalid_group"), now_iso=now_iso)
            store.record_exception(
                feedback_uid=uid, kind="unassigned", stage="assignment",
                detail="责任团队为待确认，已进入异常队列且不写飞书", payload=ai,
                attempts=1, run_id=run_id, now_iso=now_iso,
            )
            report["unassigned"] += 1
        else:
            store.resolve_exceptions(
                uid, kinds=("model_error", "model_output", "validation", "invalid_group", "unassigned"),
                now_iso=now_iso,
            )
    report["bitable"] = sync_to_bitable(store, bitable, now_iso=now_iso,
                                        max_write_retries=max_write_retries, run_id=run_id)
    report["finished_at"] = utc_iso(now_dt)
    report["summary"] = summarize_state(store)
    store.save_run(run_id, report["started_at"], report["finished_at"], predictor_name, report)
    return report


def summarize_state(store) -> dict:
    rows = store.list_feedback()
    open_exc = store.list_exceptions("open")

    def count(key):
        return dict(Counter((r.get(key) or "") for r in rows))

    return {
        "feedback_count": len(rows),
        "review_status": count("review_status"),
        "process_status": count("process_status"),
        "refund_risk": count("final_refund_risk"),
        "by_type": count("final_problem_type"),
        "bitable_linked": sum(1 for r in rows if r.get("bitable_record_id")),
        "open_exception_count": len(open_exc),
        "open_exception_kinds": dict(Counter(e["kind"] for e in open_exc)),
        "open_exceptions": [
            {"id": e["id"], "feedback_uid": e["feedback_uid"], "kind": e["kind"], "stage": e["stage"],
             "detail": e["detail"], "attempts": e["attempts"], "run_id": e["run_id"]}
            for e in open_exc
        ],
    }


def review_record(store, bitable, uid: str, *, reviewer: str, reason: str = "",
                  changes: dict | None = None, now_dt) -> dict:
    now_iso = utc_iso(_now_dt(now_dt))
    row = store.get_feedback(uid)
    if row is None:
        raise ValueError("反馈不存在: %s" % uid)
    reviewer = (reviewer or "").strip()
    if not reviewer:
        raise ValueError("reviewer 必填")
    changes = {k: v for k, v in (changes or {}).items() if v is not None}
    allowed = {"problem_type", "refund_risk", "owner_team", "group_id"}
    bad = set(changes) - allowed
    if bad:
        raise ValueError("不可修改字段: " + ", ".join(sorted(bad)))
    target = {k: row["final_" + k] for k in allowed}
    for k in ("problem_type", "refund_risk", "owner_team"):
        if k in changes:
            target[k] = changes[k]
    if "group_id" in changes:
        target["group_id"] = changes["group_id"]
        g = store.get_group(target["group_id"])
        if g is None or not g["active"]:
            raise ValueError("无效组号：%s 不在有效问题组字典内" % target["group_id"])
        if "problem_type" not in changes:
            target["problem_type"] = g["problem_type"]
        if "owner_team" not in changes:
            target["owner_team"] = g["owner_team"]
    if target["problem_type"] not in taxonomy.TYPE_NAMES:
        raise ValueError("非法 problem_type: %r" % target["problem_type"])
    if target["refund_risk"] not in taxonomy.RISK_NAMES:
        raise ValueError("非法 refund_risk: %r" % target["refund_risk"])
    if target["owner_team"] not in taxonomy.OWNER_NAMES:
        raise ValueError("非法 owner_team: %r" % target["owner_team"])
    if target["owner_team"] == "待确认":
        raise ValueError("责任团队为待确认时不能确认，请先分派到有效团队")
    g = store.get_group(target["group_id"])
    if g is None or not g["active"]:
        raise ValueError("无效组号：%s 不在有效问题组字典内" % target["group_id"])
    if g["problem_type"] != target["problem_type"]:
        raise ValueError("问题类型与问题组主类型不一致；请同步修改问题类型或改选问题组")
    if g["owner_team"] != target["owner_team"]:
        raise ValueError("责任团队与问题组主团队不一致；请同步修改责任团队或改选问题组")
    changed_final = {"final_" + k: v for k, v in target.items() if v != row["final_" + k]}
    if changed_final and not (reason or "").strip():
        raise ValueError("修改字段时 reason（修改原因）必填")
    outcome = store.save_manual_review(uid, changed_final, reviewer=reviewer, reason=reason or "", now_iso=now_iso)
    store.resolve_exceptions(uid, kinds=("unassigned",), now_iso=now_iso)
    sync_counts = {"created": 0, "updated": 0, "unchanged": 0, "failed": 0}
    if bitable is not None:
        sync_counts = sync_to_bitable(store, bitable, now_iso=now_iso, only_uids=[uid])
    return {"uid": uid, "review": outcome, "bitable": sync_counts}


def update_process_record(store, bitable, uid: str, *, process_status: str | None = None,
                         assignee: str | None = None, operator: str = "人工（CLI）", now_dt) -> dict:
    now_iso = utc_iso(_now_dt(now_dt))
    row = store.get_feedback(uid)
    if row is None:
        raise ValueError("反馈不存在: %s" % uid)
    changes = {}
    if process_status is not None:
        if process_status not in PROCESS_STATUSES:
            raise ValueError("非法 process_status: %r" % process_status)
        changes["process_status"] = process_status
    if assignee is not None:
        changes["assignee"] = str(assignee).strip()
    if not changes:
        raise ValueError("至少提供 process_status 或 assignee")
    outcome = store.update_process_fields(uid, changes, operator=operator or "人工（CLI）", now_iso=now_iso)
    row2 = store.get_feedback(uid)
    sync_counts = {"created": 0, "updated": 0, "unchanged": 0, "failed": 0}
    if bitable is not None and row2.get("final_owner_team") not in (None, "", "待确认"):
        sync_counts = sync_to_bitable(store, bitable, now_iso=now_iso, only_uids=[uid])
    return {"uid": uid, "process": outcome, "bitable": sync_counts}
