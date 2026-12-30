"""Pure metric helpers for the W4 evaluation report and workbook."""
from __future__ import annotations

import math
from collections import Counter

RISK_ORDER = ["低", "中", "高"]
OWNER_ORDER = ["产品", "运营", "客服", "销售", "待确认"]
TYPE_ORDER = [
    "功能缺陷",
    "性能与稳定性",
    "支付与退款",
    "账号与权限",
    "物流与交付",
    "服务体验",
    "咨询与建议",
]
FIELDS = ["problem_type", "refund_risk", "owner_team", "group_id"]
Z = 1.959963984540054


def ratio(hit: int, n: int) -> dict:
    """Rate + Wilson 95% score interval for a binomial proportion."""
    if n == 0:
        return {"hit": 0, "n": 0, "rate": None, "pct": "—", "wilson95": None}
    p = hit / n
    den = 1 + Z * Z / n
    center = (p + Z * Z / (2 * n)) / den
    margin = Z * math.sqrt(p * (1 - p) / n + Z * Z / (4 * n * n)) / den
    return {
        "hit": hit,
        "n": n,
        "rate": round(p, 6),
        "pct": "%.2f%%" % (p * 100),
        "wilson95": [round(max(0.0, center - margin), 4), round(min(1.0, center + margin), 4)],
    }


def confusion(labels: list[str], gold_values: list[str], pred_values: list[str]) -> dict:
    idx = {v: i for i, v in enumerate(labels)}
    m = [[0 for _ in labels] for _ in labels]
    unknown_gold, unknown_pred = [], []
    for g, p in zip(gold_values, pred_values):
        if g not in idx or p not in idx:
            if g not in idx:
                unknown_gold.append(g)
            if p not in idx:
                unknown_pred.append(p)
            continue
        m[idx[g]][idx[p]] += 1
    return {
        "labels": labels,
        "rows": "gold",
        "cols": "predicted",
        "matrix": m,
        "unknown_gold": unknown_gold,
        "unknown_pred": unknown_pred,
    }


def _sub_metrics(records: list[dict]) -> dict:
    n = len(records)
    correct = {
        f: sum(1 for r in records if r["pred"][f] == r["gold"][f]) for f in FIELDS
    }
    exact_n = sum(1 for r in records if all(r["pred"][f] == r["gold"][f] for f in FIELDS))
    return {
        "n": n,
        **{f: ratio(correct[f], n) for f in FIELDS},
        "exact_all_fields": ratio(exact_n, n),
    }


def evaluate(records: list[dict]) -> dict:
    """Evaluate records with keys uid, channel, is_edge, gold, pred, needs_review, confidence."""
    n = len(records)
    if n == 0:
        raise ValueError("no records")
    base = _sub_metrics(records)
    mismatches = []
    for r in records:
        wrong = [f for f in FIELDS if r["pred"][f] != r["gold"][f]]
        if wrong:
            mismatches.append(r["uid"])

    risk_conf = confusion(
        RISK_ORDER, [r["gold"]["refund_risk"] for r in records],
        [r["pred"]["refund_risk"] for r in records],
    )
    owner_conf = confusion(
        OWNER_ORDER, [r["gold"]["owner_team"] for r in records],
        [r["pred"]["owner_team"] for r in records],
    )

    # High-risk safety: recall/precision + whether gold-high cases got a human review.
    gold_high = [r for r in records if r["gold"]["refund_risk"] == "高"]
    pred_high = [r for r in records if r["pred"]["refund_risk"] == "高"]
    tp = sum(1 for r in gold_high if r["pred"]["refund_risk"] == "高")
    fp = sum(1 for r in pred_high if r["gold"]["refund_risk"] != "高")
    fn = sum(1 for r in gold_high if r["pred"]["refund_risk"] != "高")
    precision = tp / (tp + fp) if (tp + fp) else None
    recall = tp / (tp + fn) if (tp + fn) else None
    f1 = (
        2 * precision * recall / (precision + recall)
        if precision is not None and recall is not None and (precision + recall) > 0
        else None
    )
    high = {
        "gold_high": len(gold_high),
        "pred_high": len(pred_high),
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "recall": ratio(tp, len(gold_high)),
        "precision": ratio(tp, len(pred_high)) if pred_high else None,
        "f1": round(f1, 4) if f1 is not None else None,
        "false_negatives": [r["uid"] for r in gold_high if r["pred"]["refund_risk"] != "高"],
        "false_positives": [r["uid"] for r in pred_high if r["gold"]["refund_risk"] != "高"],
        "gold_high_not_flagged_for_review": [
            r["uid"] for r in gold_high if not r["needs_review"]
        ],
        "missed_high_not_flagged_for_review": [
            r["uid"] for r in gold_high
            if r["pred"]["refund_risk"] != "高" and not r["needs_review"]
        ],
    }

    flagged = [r for r in records if r["needs_review"]]
    unflagged = [r for r in records if not r["needs_review"]]
    mismatch_set = set(mismatches)
    review = {
        "flagged": len(flagged),
        "unflagged": len(unflagged),
        "flagged_errors": sum(1 for r in flagged if r["uid"] in mismatch_set),
        "flagged_correct": sum(1 for r in flagged if r["uid"] not in mismatch_set),
        "unflagged_errors": sum(1 for r in unflagged if r["uid"] in mismatch_set),
        "unflagged_correct": sum(1 for r in unflagged if r["uid"] not in mismatch_set),
        "errors_flagged": [r["uid"] for r in flagged if r["uid"] in mismatch_set],
        "errors_unflagged": [r["uid"] for r in unflagged if r["uid"] in mismatch_set],
        "auto_confirmed_accuracy": ratio(
            sum(1 for r in unflagged if r["uid"] not in mismatch_set), len(unflagged)
        ),
    }

    by_channel = {}
    for channel in sorted({r["channel"] for r in records}):
        by_channel[channel] = _sub_metrics([r for r in records if r["channel"] == channel])
    by_edge = {}
    for edge in ("是", "否"):
        part = [r for r in records if r["is_edge"] == edge]
        if part:
            by_edge[edge] = _sub_metrics(part)

    by_problem_type = {}
    for t in TYPE_ORDER:
        gp = [r for r in records if r["gold"]["problem_type"] == t]
        pp = [r for r in records if r["pred"]["problem_type"] == t]
        hit = sum(1 for r in gp if r["pred"]["problem_type"] == t)
        by_problem_type[t] = {
            "gold_n": len(gp),
            "pred_n": len(pp),
            "hits": hit,
            "recall": ratio(hit, len(gp)),
            "precision": ratio(hit, len(pp)),
        }

    conf_vals = [r.get("confidence") for r in records if isinstance(r.get("confidence"), (int, float))]
    confidence = None
    if conf_vals:
        correct_conf = [
            r["confidence"] for r in records
            if isinstance(r.get("confidence"), (int, float)) and r["uid"] not in mismatch_set
        ]
        wrong_conf = [
            r["confidence"] for r in records
            if isinstance(r.get("confidence"), (int, float)) and r["uid"] in mismatch_set
        ]
        confidence = {
            "min": min(conf_vals),
            "max": max(conf_vals),
            "mean": round(sum(conf_vals) / len(conf_vals), 4),
            "mean_correct": round(sum(correct_conf) / len(correct_conf), 4) if correct_conf else None,
            "mean_wrong": round(sum(wrong_conf) / len(wrong_conf), 4) if wrong_conf else None,
        }

    return {
        **base,
        "mismatch_count": len(mismatches),
        "mismatch_uids": sorted(mismatches),
        "risk_confusion": risk_conf,
        "owner_confusion": owner_conf,
        "high_risk": high,
        "review": review,
        "by_channel": by_channel,
        "by_edge": by_edge,
        "by_problem_type": by_problem_type,
        "confidence": confidence,
    }


def summarize_counts(records: list[dict]) -> dict:
    return {
        "gold_refund_risk": dict(Counter(r["gold"]["refund_risk"] for r in records)),
        "pred_refund_risk": dict(Counter(r["pred"]["refund_risk"] for r in records)),
        "needs_review": sum(1 for r in records if r["needs_review"]),
    }
