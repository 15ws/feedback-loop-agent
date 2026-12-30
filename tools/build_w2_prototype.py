# -*- coding: utf-8 -*-
"""Generate prototype/data.js from the single source of truth (W1 data).

The prototype is a W2 design artifact. Its "AI suggestions" are W1 gold labels
used as placeholders, NOT outputs from a real model run.
"""
import json
import os
import sys
from datetime import datetime

from openpyxl import load_workbook

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "tools"))
import w1_data as d  # noqa: E402

OUT = os.path.join(BASE, "w2", "prototype", "data.js")

CHANNEL_BY_CODE = {
    "APP": ("应用商店评论", "app", "#2563EB", "#EAF1FF"),
    "CS": ("客服工单", "cs", "#7C3AED", "#F1ECFF"),
    "COM": ("社群问卷", "com", "#0E9384", "#E6F7F3"),
    "SAL": ("销售/客户成功", "sal", "#B54708", "#FFF1D9"),
}
TYPE_COLOR = {
    "功能缺陷": "#2563EB",
    "性能与稳定性": "#7C3AED",
    "支付与退款": "#B42318",
    "账号与权限": "#0E7490",
    "物流与交付": "#B54708",
    "服务体验": "#C11574",
    "咨询与建议": "#475467",
}
TYPE_ORDER = [t[1] for t in d.TYPES]
RISK_ORDER = ["高", "中", "低"]
OWNER_ORDER = ["产品", "运营", "客服", "销售", "待确认"]


def read_meta():
    """Read channel + collected_at from the delivered W1 workbook (read-only)."""
    path = os.path.join(BASE, "05_模拟反馈数据集_v1.0.xlsx")
    wb = load_workbook(path, read_only=True, data_only=True)
    ws = wb["评测集_120"]
    cats = {"应用商店评论": "APP", "客服工单": "CS", "社群问卷": "COM", "销售/客户成功": "SAL"}
    meta = {}
    for values in ws.iter_rows(min_row=2, values_only=True):
        if values[0] is None:
            continue
        uid, channel, collected_at = values[0], values[1], values[2]
        if isinstance(collected_at, datetime):
            ts = collected_at.strftime("%Y-%m-%d %H:%M")
        else:
            ts = str(collected_at)[:16].replace("T", " ")
        meta[uid] = {"channel": channel, "channelCode": cats.get(channel, channel), "collectedAt": ts}
    wb.close()
    return meta


def main():
    meta = read_meta()
    groups = []
    for gid, title, typ, owner, desc in d.GROUPS:
        groups.append({"id": gid, "title": title, "type": typ, "owner": owner, "desc": desc})
    for g in groups:
        g["count"] = sum(1 for e in d.EVAL if e["gid"] == g["id"])

    type_counts = {name: 0 for name in TYPE_ORDER}
    ch_counts = {}
    risk_counts = {r: 0 for r in RISK_ORDER}
    owner_counts = {o: 0 for o in OWNER_ORDER}
    edge_count = 0
    feedbacks = []
    for e in d.EVAL:
        m = meta[e["uid"]]
        ai = {
            "problem_type": e["typ"],
            "refund_risk": e["risk"],
            "owner_team": e["owner"],
            "group_id": e["gid"],
        }
        fb = {
            "uid": e["uid"],
            "channel": m["channel"],
            "channelCode": m["channelCode"],
            "collectedAt": m["collectedAt"],
            "text": e["text"],
            "ai": dict(ai),
            "final": dict(ai),
            "status": "待复核" if e["risk"] == "高" else "已确认",
            "isEdge": e["edge"] == "是",
            "note": e["note"],
        }
        feedbacks.append(fb)
        type_counts[e["typ"]] += 1
        ch_counts[m["channel"]] = ch_counts.get(m["channel"], 0) + 1
        risk_counts[e["risk"]] += 1
        owner_counts[e["owner"]] += 1
        edge_count += 1 if e["edge"] == "是" else 0

    data = {
        "meta": {
            "version": "W2 prototype v1.0",
            "generated": "2026-12-18",
            "truth": (
                "演示原型｜AI 建议暂用 W1 人工 gold 标注占位，不是 Dify 真实模型输出；"
                "所有数字仅用于界面与流程演示，不代表模型效果。"
            ),
            "total": len(d.EVAL),
            "pending": sum(1 for f in feedbacks if f["status"] == "待复核"),
            "edgeCount": edge_count,
        },
        "channelMeta": [
            {"name": "应用商店评论", "code": "APP", "short": "应用商店", "color": "#2563EB", "bg": "#EAF1FF"},
            {"name": "客服工单", "code": "CS", "short": "客服工单", "color": "#7C3AED", "bg": "#F1ECFF"},
            {"name": "社群问卷", "code": "COM", "short": "社群问卷", "color": "#0E9384", "bg": "#E6F7F3"},
            {"name": "销售/客户成功", "code": "SAL", "short": "销售/客户成功", "color": "#B54708", "bg": "#FFF1D9"},
        ],
        "typeColors": TYPE_COLOR,
        "typeOrder": TYPE_ORDER,
        "riskOrder": RISK_ORDER,
        "ownerOrder": OWNER_ORDER,
        "riskCounts": risk_counts,
        "ownerCounts": owner_counts,
        "channelCounts": ch_counts,
        "typeCounts": type_counts,
        "groups": groups,
        "feedbacks": feedbacks,
        "initialLogs": [
            {
                "ts": "2026-12-18 09:30",
                "actor": "系统",
                "action": "演示批次载入",
                "detail": "120 条反馈（4 个渠道）已生成 feedback_uid；31 个问题组就绪。",
            },
            {
                "ts": "2026-12-18 09:30",
                "actor": "系统",
                "action": "演示复核队列",
                "detail": "高退款风险 21 条进入「待复核」，其余 99 条为「已确认」初始演示状态。",
            },
        ],
        "exceptions": [
            {
                "id": "EX-20261218-01",
                "code": "EX-VALIDATION / 无效组号",
                "category": "invalid_group",
                "categoryLabel": "无效组号",
                "title": "组号 G99 不在问题组字典",
                "uid": "EX-DEMO-01",
                "channel": "客服工单",
                "occurredAt": "2026-12-18 09:30",
                "text": "App 一打开就闪退，重装以后还是不行，能尽快修一下吗？",
                "aiOutput": {
                    "problem_type": "性能与稳定性",
                    "refund_risk": "低",
                    "owner_team": "产品",
                    "group_id": "G99",
                },
                "errorDetail": "group_id = G99 不在 v1 字典 G01–G31 内；校验先于写回执行。",
                "systemAction": "不写入飞书；反馈停留在异常队列，等待人工选择有效组号。",
                "suggestion": "从 31 个有效组中选择；本示例更接近 G01「闪退 / 崩溃打不开」。",
                "actionLabel": "选择有效组",
                "severity": "warn",
            },
            {
                "id": "EX-20261218-02",
                "code": "EX-UNASSIGNED / 未分配",
                "category": "unassigned",
                "categoryLabel": "未分配",
                "title": "责任团队为「待确认」，未分配",
                "uid": "EX-DEMO-02",
                "channel": "客服工单",
                "occurredAt": "2026-12-18 09:30",
                "text": "怎么回事？",
                "aiOutput": {
                    "problem_type": "咨询与建议",
                    "refund_risk": "低",
                    "owner_team": "待确认",
                    "group_id": "G16",
                },
                "errorDetail": "owner_team = 待确认；缺少可判断的主题信息。",
                "systemAction": "标为「待分派」并隔离；不推送、不计入已分配。",
                "suggestion": "先补充上下文或指派团队；在补齐前保持待确认，不强行派单。",
                "actionLabel": "指派团队",
                "severity": "warn",
            },
            {
                "id": "EX-20261218-03",
                "code": "EX-SCHEMA / 模型格式",
                "category": "schema_error",
                "categoryLabel": "模型格式",
                "title": "模型输出缺少 refund_risk 字段",
                "uid": "EX-DEMO-03",
                "channel": "应用商店评论",
                "occurredAt": "2026-12-18 09:30",
                "text": "用券下单一直报错，最后比活动价多付了二十多块。",
                "aiOutput": {
                    "problem_type": "功能缺陷",
                    "owner_team": "产品",
                    "group_id": "G03",
                    "_missing": "refund_risk",
                },
                "errorDetail": "schema 校验失败：缺少必填字段 refund_risk；JSON 本身可解析。",
                "systemAction": "解析器拦截；自动重试上限 2 次，仍失败则进入异常队列，不抛裸异常。",
                "suggestion": "重跑该条；仍失败则人工补齐。金额争议未明确退款，建议按「中」核对。",
                "actionLabel": "重新执行",
                "severity": "amber",
            },
            {
                "id": "EX-20261218-04",
                "code": "EX-WRITEBACK / 写回失败",
                "category": "writeback_failed",
                "categoryLabel": "写回失败",
                "title": "飞书多维表格写入超时（重试 2 次失败）",
                "uid": "EX-DEMO-04",
                "channel": "销售 / 客户成功",
                "occurredAt": "2026-12-18 09:30",
                "text": "客户问企业年货团购 200 份的报价，希望本周给方案。",
                "aiOutput": {
                    "problem_type": "咨询与建议",
                    "refund_risk": "低",
                    "owner_team": "销售",
                    "group_id": "G18",
                },
                "errorDetail": "飞书 API 写回超时，重试 2 次仍失败；本地结果已保留。",
                "systemAction": "未丢数据；标记 EX-WRITEBACK，等待重试写回（W3 接入后生效）。",
                "suggestion": "先检查多维表格权限和连接；重试时用 feedback_uid 做幂等 upsert，不重复建行。",
                "actionLabel": "重试写回",
                "severity": "danger",
            },
        ],
    }

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write("/* This file is generated by tools/build_w2_prototype.py. Do not edit by hand. */\n")
        f.write("window.FL_DATA = ")
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.write(";\n")

    print("Wrote:", OUT)
    print("feedbacks:", len(feedbacks), "groups:", len(groups))
    print("types:", type_counts)
    print("channel:", ch_counts)
    print("risk:", risk_counts, "owner:", owner_counts)
    print("pending:", data["meta"]["pending"], "edge:", edge_count)
    print("group counts:", {g["id"]: g["count"] for g in groups})


if __name__ == "__main__":
    main()
