#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Build the W4 measured evaluation artefacts from read-only production data.

Inputs
  w3/runtime/feedback_ops_prod.sqlite3   real Dify v1.0 run, 120 rows
  w4/results/dev20_dify_v1.0.json        real Dify v1.0 DEV-20 probe
  w1_data.EVAL / DEV                     frozen gold labels
  06_评测记录模板_v1.0.xlsx               template (never overwritten)

Outputs
  w4/results/evaluation.json             auditable numbers + provenance
  w4/results/W4_评测实测_v1.0.xlsx        filled copy + sheet 07 v1.1 replay

The v1.1 numbers are a deterministic policy-layer replay on the SAME real
v1.0 outputs. No new model call and no DB write are performed here.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import statistics
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

import w1_data  # noqa: E402
from w4.retest.badcases import BADCASES, BADCASE_BY_UID, CATEGORY_ORDER, as_excel_row  # noqa: E402
from w4.retest.metrics import FIELDS, evaluate  # noqa: E402
from w4.retest.rules_v1_1 import RULE_VERSION, RULES, apply_rule_layer, apply_to_flat_row  # noqa: E402

DB_PATH = ROOT / "w3" / "runtime" / "feedback_ops_prod.sqlite3"
PROBE_PATH = ROOT / "w4" / "results" / "dev20_dify_v1.0.json"
TEMPLATE_PATH = ROOT / "06_评测记录模板_v1.0.xlsx"
OUT_DIR = ROOT / "w4" / "results"
OUT_JSON = OUT_DIR / "evaluation.json"
OUT_XLSX = OUT_DIR / "W4_评测实测_v1.0.xlsx"

EVAL_GOLD = {x["uid"]: x for x in w1_data.EVAL}
DEV_GOLD = {x["uid"]: x for x in w1_data.DEV}
GROUP_BY_ID = {g[0]: g for g in w1_data.GROUPS}
CHANNEL_LABELS = ["应用商店评论", "客服工单", "社群问卷", "销售/客户成功"]


def now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1_048_576), b""):
            h.update(block)
    return h.hexdigest()


def gold4(entry: dict) -> dict:
    return {
        "problem_type": entry["typ"],
        "refund_risk": entry["risk"],
        "owner_team": entry["owner"],
        "group_id": entry["gid"],
    }


def to_bool(value) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    return str(value).strip().lower() in {"true", "1", "yes", "是"}


def to_reasons(value) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(x).strip() for x in value if str(x).strip()]
    text = str(value).strip()
    if not text:
        return []
    if text.startswith("["):
        try:
            parsed = json.loads(text)
            if isinstance(parsed, list):
                return [str(x).strip() for x in parsed if str(x).strip()]
        except json.JSONDecodeError:
            pass
    return [x.strip() for x in text.replace("。", "；").split("；") if x.strip()]


def load_prod():
    if not DB_PATH.exists():
        raise FileNotFoundError(DB_PATH)
    uri = "file:" + DB_PATH.as_posix() + "?mode=ro"
    con = sqlite3.connect(uri, uri=True)
    con.row_factory = sqlite3.Row
    try:
        rows = [dict(r) for r in con.execute("SELECT * FROM feedback")]
        runs = [dict(r) for r in con.execute(
            "SELECT run_id, started_at, finished_at, predictor, report_json FROM runs ORDER BY started_at"
        )]
        review_counts = dict(con.execute(
            "SELECT review_status, COUNT(*) FROM feedback GROUP BY review_status"
        ).fetchall())
        process_counts = dict(con.execute(
            "SELECT process_status, COUNT(*) FROM feedback GROUP BY process_status"
        ).fetchall())
        linked = con.execute(
            "SELECT COUNT(*) FROM feedback WHERE bitable_record_id IS NOT NULL AND bitable_record_id <> ''"
        ).fetchone()[0]
        n_exceptions = con.execute("SELECT COUNT(*) FROM exceptions WHERE status='open'").fetchone()[0]
        reminders = con.execute("SELECT COUNT(*) FROM reminders").fetchone()[0]
        reminder_slots = [r[0] for r in con.execute(
            "SELECT DISTINCT slot_key FROM reminders ORDER BY slot_key"
        ).fetchall()]
    finally:
        con.close()
    return {
        "rows": rows, "runs": runs, "review_counts": review_counts,
        "process_counts": process_counts, "bitable_linked": linked,
        "open_exceptions": n_exceptions, "reminders": reminders,
        "reminder_slots": reminder_slots,
    }


def make_baseline_record(row: dict) -> dict:
    entry = EVAL_GOLD[row["feedback_uid"]]
    return {
        "uid": row["feedback_uid"],
        "channel": row["channel"],
        "is_edge": entry["edge"],
        "gold": gold4(entry),
        "pred": {
            "problem_type": row["ai_problem_type"],
            "refund_risk": row["ai_refund_risk"],
            "owner_team": row["ai_owner_team"],
            "group_id": row["ai_group_id"],
        },
        "needs_review": to_bool(row["ai_needs_human_review"]),
        "confidence": row["ai_confidence"],
    }


def make_replay_record(row: dict, base: dict) -> tuple[dict, dict]:
    out = apply_to_flat_row(row)
    record = dict(base)
    record["pred"] = {f: out[f] for f in FIELDS}
    record["needs_review"] = bool(out["needs_human_review"])
    return record, out


def flat_diff(old: dict, new: dict) -> list[str]:
    return [f for f in FIELDS if old[f] != new[f]]


def fmt_change(change: dict) -> str:
    labels = {
        "problem_type": "问题类型", "refund_risk": "退款风险",
        "owner_team": "责任团队", "group_id": "问题组",
    }
    return f"{labels.get(change['field'], change['field'])} {change['old']}→{change['new']}"


def rule_summary(replay_details: list[dict]) -> dict:
    triggers = defaultdict(list)
    for d in replay_details:
        for rid in d["rule_ids"]:
            triggers[rid].append(d["uid"])
    return {
        "rule_version": RULE_VERSION,
        "rules": {
            rid: {
                "title": RULES[rid]["title"],
                "reason": RULES[rid]["reason"],
                "fields": RULES[rid]["fields"],
                "changed_count": len(triggers.get(rid, [])),
                "changed_uids": triggers.get(rid, []),
            }
            for rid in RULES
        },
    }


def evaluate_dev20() -> dict:
    probe = json.loads(PROBE_PATH.read_text(encoding="utf-8"))
    raw_items = probe.get("items", [])
    if len(raw_items) != 20:
        raise ValueError(f"expected 20 DEV probe items, got {len(raw_items)}")
    items_by_uid = {x["uid"]: x for x in raw_items}
    records_before, records_after, details, latencies = [], [], [], []
    for entry in w1_data.DEV:
        uid = entry["uid"]
        item = items_by_uid[uid]
        out = item.get("outputs") or {}
        if out.get("parse_status") != "ok":
            raise ValueError(f"DEV {uid} is not a successful parsed Dify output: {out.get('parse_status')}")
        pred = {f: out.get(f) for f in FIELDS}
        needs = to_bool(out.get("needs_human_review"))
        reasons = to_reasons(out.get("review_reasons"))
        conf = float(out.get("confidence")) if out.get("confidence") is not None else None
        base = {
            "uid": uid, "channel": item["channel"], "is_edge": entry["edge"],
            "gold": gold4(entry), "pred": pred, "needs_review": needs, "confidence": conf,
        }
        after_out = apply_rule_layer(
            raw_text=item["raw_text"], problem_type=pred["problem_type"],
            refund_risk=pred["refund_risk"], owner_team=pred["owner_team"],
            group_id=pred["group_id"], review_reasons=reasons,
            needs_human_review=needs, group_title=out.get("group_title"),
        )
        after = dict(base)
        after["pred"] = {f: after_out[f] for f in FIELDS}
        after["needs_review"] = bool(after_out["needs_human_review"])
        records_before.append(base)
        records_after.append(after)
        details.append({
            "uid": uid, "baseline_diff": flat_diff(pred, base["gold"]),
            "after_diff": flat_diff(after["pred"], base["gold"]),
            "rules": after_out["rule_ids"], "rule_changes": after_out["field_changes"],
            "baseline_needs_review": needs, "after_needs_review": after["needs_review"],
            "confidence": conf, "review_reasons": reasons,
        })
        for a in item.get("attempts", []):
            if a.get("latency_seconds") is not None:
                latencies.append(float(a["latency_seconds"]))

    m_before = evaluate(records_before)
    m_after = evaluate(records_after)
    t0 = datetime.fromisoformat(probe["started_at"].replace("Z", "+00:00"))
    t1 = datetime.fromisoformat(probe["finished_at"].replace("Z", "+00:00"))
    wall_seconds = round((t1 - t0).total_seconds(), 2)
    latency = {
        "request_count": len(latencies),
        "successes": sum(1 for x in raw_items if x.get("outputs")),
        "failed": sum(1 for x in raw_items if not x.get("outputs")),
        "sum_request_latency_seconds": round(sum(latencies), 2),
        "mean_seconds": round(statistics.mean(latencies), 3),
        "median_seconds": round(statistics.median(latencies), 3),
        "min_seconds": min(latencies), "max_seconds": max(latencies),
        "wall_seconds": wall_seconds,
        "started_at_utc": probe["started_at"], "finished_at_utc": probe["finished_at"],
    }
    return {
        "scope": "DEV-20 out-of-sample rule check, NOT the official EVAL-120 score",
        "probe_path": str(PROBE_PATH.relative_to(ROOT)),
        "probe_model_run": "real Dify v1.0 workflow on 2026-12-19; no prompt change",
        "baseline": m_before, "after_rule_replay": m_after,
        "details": details, "latency": latency,
    }


def build_workbook(rows_by_uid: dict, base_records: list[dict], after_records: list[dict],
                   replay_details: list[dict], metrics: dict) -> None:
    if not TEMPLATE_PATH.exists():
        raise FileNotFoundError(TEMPLATE_PATH)
    wb = load_workbook(TEMPLATE_PATH)
    ws02 = wb["02_逐条对照_120"]
    ws01 = wb["01_指标概览"]
    ws03 = wb["03_badcase记录"]
    ws04 = wb["04_计时记录"]
    ws05 = wb["05_校验用例"]

    base_by_uid = {r["uid"]: r for r in base_records}
    after_by_uid = {r["uid"]: r for r in after_records}
    detail_by_uid = {d["uid"]: d for d in replay_details}

    # --- 02: fill observed AI fields; leave gold/formulas untouched ---
    seen_uids = []
    for ridx in range(2, 122):
        uid = ws02.cell(ridx, 1).value
        seen_uids.append(uid)
        row = rows_by_uid[uid]
        base = base_by_uid[uid]
        after = after_by_uid[uid]
        detail = detail_by_uid[uid]
        for col, field in ((10, "problem_type"), (11, "refund_risk"), (12, "owner_team"), (13, "group_id")):
            ws02.cell(ridx, col).value = base["pred"][field]
        bad = [f for f in FIELDS if base["pred"][f] != base["gold"][f]]
        if bad:
            parts = []
            for f in bad:
                label = {"problem_type": "类型", "refund_risk": "风险", "owner_team": "团队", "group_id": "组号"}[f]
                parts.append(f"{label} {base['pred'][f]}→gold {base['gold'][f]}")
            if detail["rule_ids"]:
                note = "基线错（" + "；".join(parts) + "）；v1.1 " + "、".join(detail["rule_ids"]) + " 回放已修复；仍标人工复核"
            else:
                case = BADCASE_BY_UID.get(uid)
                note = "基线错（" + "；".join(parts) + "）；" + (
                    case["id"] + " 待标注裁决，不用规则硬改" if case else "未修复"
                )
        elif detail["rule_ids"]:
            note = "基线正确；v1.1 规则 " + "、".join(detail["rule_ids"]) + " 触发并标人工复核（边界维护）"
        else:
            note = "基线正确；" + ("模型自查/闸门标待复核" if base["needs_review"] else "自动确认区")
        ws02.cell(ridx, 18).value = note
    if seen_uids != [x["uid"] for x in w1_data.EVAL]:
        raise ValueError("template row order no longer matches w1_data.EVAL")

    # --- 01: hand-written conclusion only; all metric cells remain formulas ---
    b, a = metrics["baseline"], metrics["rule_replay"]
    ws01["B24"] = (
        f"真实 Dify v1.0 基线：类型 {b['problem_type']['hit']}/{b['n']}（{b['problem_type']['pct']}）、"
        f"高风险召回 {b['high_risk']['recall']['pct']}、团队 {b['owner_team']['pct']}、归组 {b['group_id']['pct']}；"
        f"v1.1 规则回放：类型不变，风险 {a['refund_risk']['pct']}、高风险召回 {a['high_risk']['recall']['pct']}、"
        f"团队/归组均 {a['owner_team']['pct']}。是同一批输出的规则层修复（样本内），不是新模型重跑。"
    )
    ws01["B25"] = (
        "①计时实验尚未进行：需同一真人、同批120条、同一任务定义，且AI等待计入；04表留空，不宣称省时或42.1%。"
        "②v1.1只是规则回放，未改Dify在线prompt/未重新调用模型，不能外推泛化或上线效果。"
        "③4个口径争议（APP-021/CS-004/CS-011/SAL-020）未用规则硬修，且DEV-20暴露1条新冲突；"
        "④归组/分派按gold全量120评估，非盲抽30条；仅1名标注者、模拟数据、单次模型运行，无人工一致性κ。"
    )
    ws01["B24"].alignment = Alignment(wrap_text=True, vertical="top")
    ws01["B25"].alignment = Alignment(wrap_text=True, vertical="top")

    # --- 03: exactly 13 real baseline errors ---
    if len(BADCASES) != metrics["baseline"]["mismatch_count"]:
        raise ValueError("badcase catalog no longer matches mismatch count")
    for i, case in enumerate(BADCASES, start=2):
        for j, value in enumerate(as_excel_row(case), start=1):
            c = ws03.cell(i, j, value)
            c.alignment = Alignment(wrap_text=True, vertical="top")
    fill_fixed = PatternFill("solid", fgColor="E2F0D9")
    fill_open = PatternFill("solid", fgColor="FFF2CC")
    for i, case in enumerate(BADCASES, start=2):
        fill = fill_fixed if case["status"] == "fixed" else fill_open
        for j in range(1, 14):
            ws03.cell(i, j).fill = fill
    for col, width in {"A": 8, "B": 12, "C": 34, "D": 11, "E": 12, "F": 25, "G": 25,
                       "H": 46, "I": 48, "J": 10, "K": 24, "L": 12, "M": 12}.items():
        ws03.column_dimensions[col].width = width
    ws03.row_dimensions[1].height = 34
    for i in range(2, 15):
        ws03.row_dimensions[i].height = 112

    # --- 04: intentionally left unmeasured (template "否") ---
    for i in range(2, 6):
        ws04.cell(i, 9).value = "W4 未执行：待同一真人按统一任务定义实测；不得用模型时延或估算值代填"
        assert ws04.cell(i, 4).value == "否"

    # --- 05: fill only observed outcomes; TC-10 is an honest gap ---
    checks = {
        "TC-01": (
            "缺 problem_type → ValidationProblem(validation)，不写 feedback；模型输出类失败重试至上限后进 exceptions",
            "是", "W3 pytest test_validate_ai_gate（REQUIRED 同一分支）；生产 120 条 0 失败、0 open exception",
        ),
        "TC-02": (
            "owner 为空→枚举校验拦截(validation)不写 feedback；owner=待确认→存 feedback但标 unassigned、不写 Bitable，人工改有效值后解异常并同步",
            "是", "W3 pytest：validation 拦截 + unassigned→manual assignment；端到端未分配隔离",
        ),
        "TC-03": (
            "group=G999/停用组 → invalid_group，不写 feedback；记录 exceptions(stage=dify)，恢复组字典后可成功",
            "是", "W3 pytest invalid-group exception + recovery；无真实飞书脏写",
        ),
        "TC-04": (
            "非法枚举（如 problem_type=其他）→ ValidationProblem(validation)，不写 feedback",
            "是", "W3 pytest test_validate_ai_gate",
        ),
        "TC-05": (
            "空 raw_text → source_invalid，不调用模型、不进 feedback/异常队列（随后写进 run failure report）",
            "是", "W3 pytest source-contract / blank text",
        ),
        "TC-06": (
            "首写新 uid 新增 1 行 created；真实模拟首跑 inserted=120 / bitable created=120",
            "是", "w3/artifacts/01_run_eval_first.json（离线）+ 真实 prod 全量 run report",
        ),
        "TC-07": (
            "同 uid 且 AI 与源字段不变 → unchanged，不增行、不更新 Bitable（等价幂等；不是返回 updated）",
            "是", "W3 pytest：真实模拟二次 run，120 行不变，模拟表 unchanged=120/record_id不变",
        ),
        "TC-08": (
            "同 uid AI 变化 → ai_refreshed、写 ai 审计；保留人工 final 并置待复核；无新增行",
            "是", "W3 pytest AI-refresh preserves human final；prod 全量有 inserted40/un122/ai_refreshed69但总行120",
        ),
        "TC-09": (
            "人工改 final 保留 ai 原值，写 reviewer/reviewed_at/reason 与 manual_edit 审计（旧值→新值），同步该 uid",
            "是", "W3 pytest manual-review audit + real 模拟/SQLite 验证（W3 演示 APP-004）",
        ),
        "TC-10": (
            "W2 HTML 只有合并/拆分演示；W3 后端只实现单条移组(group_history)，没有组级合并/拆分 API 或通过测试",
            "否", "未覆盖：已知工程缺口，不得宣称13项全过；需W5补后端组操作与审计",
        ),
        "TC-11": (
            "Windows 计划任务每日 09:30/17:30 调 wrapper；候选仅 待处理/处理中 且本槽未提醒；发成功才标记，已处理不进候选",
            "是", "真实 prod reminders 表有2个slot记录；w3/artifacts 30/31/32 验证 dry-run→send→repeat=0；用户确认计划任务成功",
        ),
        "TC-12": (
            "写回可重试异常重试至上限，仍失败→exceptions(write_failed)、本地 feedback 保留，后续只重试指定 uid 成功",
            "是", "W3 pytest write failure→write_failed→recovery；SimulatedBitable 失败注入",
        ),
        "TC-13": (
            "超时后按同 feedback_uid upsert，只补写原记录、不重复；生产表 record_id 由本地映射复用",
            "是", "W3 pytest retry/replay no-duplicate；真实 prod bitable_linked=120、feedback_count=120",
        ),
    }
    for i in range(2, 15):
        tc = ws05.cell(i, 1).value
        actual, passed, evidence = checks[tc]
        ws05.cell(i, 6).value = actual
        ws05.cell(i, 7).value = passed
        ws05.cell(i, 8).value = evidence
        for j in (6, 8):
            ws05.cell(i, j).alignment = Alignment(wrap_text=True, vertical="top")
        if passed == "否":
            for j in range(1, 9):
                ws05.cell(i, j).fill = PatternFill("solid", fgColor="FFF2CC")
    for col, width in {"C": 24, "D": 24, "E": 42, "F": 58, "H": 52}.items():
        ws05.column_dimensions[col].width = width
    ws05.append([])
    ws05.cell(18, 1).value = "W4 填写口径"
    ws05.cell(18, 2).value = (
        "本表依据 W3 已跑 pytest 16 项与真实 prod 运行/提醒记录回填；"
        "TC-10 后端组级合并/拆分未覆盖（否）。P0（TC-01~07+09+11）均通过，但13项不是全过。"
    )
    ws05.cell(18, 2).alignment = Alignment(wrap_text=True)

    # --- 07: the v1.1 replay tab ---
    ws = wb.create_sheet("07_v1.1复测")
    ncols = 16
    ws.cell(1, 1).value = "07 v1.1 规则层复测 ｜ 同一批真实 Dify v1.0 输出的本地回放（不是新的模型运行）"
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=ncols)
    ws.cell(1, 1).font = Font(bold=True, size=13, color="1F3864")
    ws.cell(2, 1).value = (
        "读法：与02表v1.0基线对比。v1.1仅改规则层（R1–R7），改值必附加规则理由并强制人工复核；"
        "gold与原始AI值均未改。9条错例被同集修复，4条仍待裁决；这是样本内回放，不能当作新模型泛化准确率。"
    )
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=ncols)
    ws.cell(2, 1).alignment = Alignment(wrap_text=True, vertical="top")
    ws.row_dimensions[2].height = 34
    headers = [
        "feedback_uid", "渠道", "Gold\n退款风险", "v1.0\n退款风险", "v1.1\n退款风险",
        "Gold\n责任团队", "v1.0\n责任团队", "v1.1\n责任团队", "Gold\n组号", "v1.0\n组号", "v1.1\n组号",
        "触发规则", "改动字段（旧→新）", "v1.0\n人工复核", "v1.1\n人工复核", "本行结论",
    ]
    head_fill = PatternFill("solid", fgColor="1F4E78")
    for j, h in enumerate(headers, start=1):
        c = ws.cell(3, j, h)
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = head_fill
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[3].height = 30
    ws.freeze_panes = "D4"
    ws.auto_filter.ref = f"A3:P{3 + len(base_records)}"
    green = PatternFill("solid", fgColor="E2F0D9")
    yellow = PatternFill("solid", fgColor="FFF2CC")
    thin = Side(style="thin", color="D9D9D9")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    for idx, rec in enumerate(base_records):
        ridx = 4 + idx
        uid = rec["uid"]
        detail = detail_by_uid[uid]
        bpred, apred, gold = rec["pred"], after_records[idx]["pred"], rec["gold"]
        values = [
            uid, rec["channel"], gold["refund_risk"], bpred["refund_risk"], apred["refund_risk"],
            gold["owner_team"], bpred["owner_team"], apred["owner_team"],
            gold["group_id"], bpred["group_id"], apred["group_id"],
            "、".join(detail["rule_ids"]) if detail["rule_ids"] else "—",
            "；".join(fmt_change(c) for c in detail["rule_changes"]) if detail["rule_changes"] else "—",
            "是" if rec["needs_review"] else "否", "是" if after_records[idx]["needs_review"] else "否",
        ]
        wrong_after = flat_diff(apred, gold)
        if detail["rule_ids"]:
            values.append("已修复（规则回放，仍需人工复核）" if not wrong_after else "规则改动后仍与gold不一致")
            fill = green
        elif wrong_after:
            values.append("待裁决/未修复")
            fill = yellow
        else:
            values.append("原已正确")
            fill = None
        for j, v in enumerate(values, start=1):
            c = ws.cell(ridx, j, v)
            c.border = border
            c.alignment = Alignment(wrap_text=(j >= 12), vertical="top")
            if fill is not None:
                c.fill = fill
    widths = {"A": 13, "B": 18, "C": 9, "D": 9, "E": 9, "F": 10, "G": 10, "H": 10,
              "I": 7, "J": 7, "K": 7, "L": 34, "M": 32, "N": 10, "O": 10, "P": 25}
    for col, width in widths.items():
        ws.column_dimensions[col].width = width

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    wb.save(OUT_XLSX)


def main() -> int:
    prod = load_prod()
    rows = prod["rows"]
    if len(rows) != 120:
        raise ValueError(f"expected 120 feedback rows, got {len(rows)}")
    rows_by_uid = {r["feedback_uid"]: r for r in rows}
    missing = set(EVAL_GOLD) - set(rows_by_uid)
    extra = set(rows_by_uid) - set(EVAL_GOLD)
    if missing or extra:
        raise ValueError(f"EVAL/prod uid mismatch missing={sorted(missing)} extra={sorted(extra)}")

    base_records = [make_baseline_record(rows_by_uid[e["uid"]]) for e in w1_data.EVAL]
    after_records, replay_details = [], []
    for rec in base_records:
        row = rows_by_uid[rec["uid"]]
        arec, out = make_replay_record(row, rec)
        after_records.append(arec)
        replay_details.append({
            "uid": rec["uid"], "channel": rec["channel"],
            "baseline": rec["pred"], "after": arec["pred"], "gold": rec["gold"],
            "rule_ids": out["rule_ids"], "rule_changes": out["field_changes"],
            "rule_reasons": out["review_reasons"],
            "baseline_needs_review": rec["needs_review"],
            "after_needs_review": arec["needs_review"],
        })

    # Verify the replay only corrected errors, never changed a correct value.
    for rec, arec in zip(base_records, after_records):
        for f in FIELDS:
            if arec["pred"][f] != rec["pred"][f] and rec["pred"][f] == rec["gold"][f]:
                raise AssertionError(f"rule changed a correct value: {rec['uid']} {f}")

    base = evaluate(base_records)
    after = evaluate(after_records)
    dev = evaluate_dev20()
    changed = [d for d in replay_details if d["rule_ids"]]
    unchanged_after = [r["uid"] for r in after_records if r["uid"] not in after["mismatch_uids"]]
    if after["mismatch_uids"] != ["APP-021", "CS-004", "CS-011", "SAL-020"]:
        raise AssertionError("unexpected remaining errors after rule replay: " + str(after["mismatch_uids"]))
    if set(changed_uids := [d["uid"] for d in changed]) != set(base["mismatch_uids"]) - set(after["mismatch_uids"]):
        raise AssertionError("changed uids do not equal fixed uids: " + str(changed_uids))
    if dev["after_rule_replay"]["mismatch_uids"] != dev["baseline"]["mismatch_uids"]:
        raise AssertionError("rule replay changed DEV-20 errors")
    if dev["details"] and any(d["rules"] for d in dev["details"]):
        raise AssertionError("DEV-20 unexpectedly triggered a v1.1 rule")

    runs_120 = []
    for run in prod["runs"]:
        try:
            rep = json.loads(run["report_json"] or "{}")
        except json.JSONDecodeError:
            continue
        if rep.get("source_count") == 120:
            runs_120.append({
                "run_id": run["run_id"], "predictor": run["predictor"],
                "started_at": run["started_at"], "finished_at": run["finished_at"],
                "processed": rep.get("processed"), "accepted": rep.get("accepted"),
                "inserted": rep.get("inserted"), "unchanged": rep.get("unchanged"),
                "ai_refreshed": rep.get("ai_refreshed"), "failed": rep.get("failed"),
                "unassigned": rep.get("unassigned"), "bitable": rep.get("bitable"),
                "summary": rep.get("summary"),
            })
    if not runs_120:
        raise ValueError("no 120-item production run found")

    categories = {c: 0 for c in CATEGORY_ORDER}
    for c in BADCASES:
        categories[c["category"]] += 1
    modules = Counter(c["module"] for c in BADCASES)
    fixed = [c["uid"] for c in BADCASES if c["status"] == "fixed"]
    open_cases = [c["uid"] for c in BADCASES if c["status"] == "open"]
    if sorted(fixed) != sorted(changed_uids):
        raise AssertionError("fixed catalog does not equal rule-changed uids")
    badcase_summary = {
        "total": len(BADCASES), "fixed_by_rule_replay": len(fixed),
        "open_for_adjudication": len(open_cases),
        "open_uids": open_cases, "fixed_uids": fixed,
        "by_category": categories, "by_module": dict(modules),
        "dev20_new_conflict": next(
            (d["uid"] for d in dev["details"] if d["baseline_diff"]), None
        ),
    }
    ruleinfo = rule_summary(replay_details)
    acceptance_base = {
        "problem_type>=0.90": base["problem_type"]["rate"] >= 0.90,
        "high_risk_recall>=0.90": base["high_risk"]["recall"]["rate"] >= 0.90,
        "owner_team>=0.85": base["owner_team"]["rate"] >= 0.85,
        "group_id>=0.85": base["group_id"]["rate"] >= 0.85,
        "timing_saving>=40%": None,
    }
    acceptance_after = {
        "problem_type>=0.90": after["problem_type"]["rate"] >= 0.90,
        "high_risk_recall>=0.90": after["high_risk"]["recall"]["rate"] >= 0.90,
        "owner_team>=0.85": after["owner_team"]["rate"] >= 0.85,
        "group_id>=0.85": after["group_id"]["rate"] >= 0.85,
        "timing_saving>=40%": None,
    }
    result = {
        "schema": "feedback-agent.w4.evaluation.v1.0",
        "generated_at_utc": now_utc(),
        "provenance": {
            "source_db": str(DB_PATH.relative_to(ROOT)),
            "source_db_sha256": sha256(DB_PATH),
            "template": str(TEMPLATE_PATH.relative_to(ROOT)),
            "template_sha256": sha256(TEMPLATE_PATH),
            "gold_source": "tools/w1_data.py (EVAL=120, DEV=20); frozen gold not modified",
            "official_score": "EVAL-120; DEV-20 is only a diagnostic and not in the 120 score",
            "retest_limit": (
                "v1.1 is a deterministic rule replay on the same real Dify v1.0 outputs; "
                "no new LLM response, no prompt edit, no online DB write."
            ),
            "model_run_120": runs_120[-1],
        },
        "db_state": {
            "feedback_count": len(rows), "review_counts": prod["review_counts"],
            "process_counts": prod["process_counts"], "bitable_linked": prod["bitable_linked"],
            "open_exceptions": prod["open_exceptions"], "reminders": prod["reminders"],
            "reminder_slots": prod["reminder_slots"],
        },
        "baseline": base,
        "rule_replay": {
            **after,
            "version": RULE_VERSION,
            "scope": "same-set EVAL-120 deterministic post-rule replay; not a fresh model run",
            "changed_count": len(changed),
            "fixed_uids": sorted(changed_uids),
            **ruleinfo,
        },
        "badcase_summary": badcase_summary,
        "acceptance": {"baseline": acceptance_base, "rule_replay": acceptance_after,
                       "timing": "not_measured_requires_real_human_experiment"},
        "dev20": dev,
        "replay_changes": changed,
    }
    result["rule_replay"].pop("fixed_uids", None)
    result["rule_replay"]["fixed_uids"] = sorted(changed_uids)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    build_workbook(rows_by_uid, base_records, after_records, replay_details, result)
    print("W4 metrics:")
    for label, m in (("baseline", base), ("rule_replay", after)):
        print(" ", label, "type", m["problem_type"]["pct"], "risk", m["refund_risk"]["pct"],
              "owner", m["owner_team"]["pct"], "group", m["group_id"]["pct"],
              "high-recall", m["high_risk"]["recall"]["pct"],
              "high-precision", m["high_risk"]["precision"]["pct"],
              "flagged", m["review"]["flagged"], "mismatch", m["mismatch_uids"])
    print("  dev20 before", dev["baseline"]["mismatch_uids"],
          "after", dev["after_rule_replay"]["mismatch_uids"], "rules", sum(len(d["rules"]) for d in dev["details"]))
    print("  dev20 latency", dev["latency"])
    print("wrote", OUT_JSON.relative_to(ROOT), OUT_XLSX.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
