# -*- coding: utf-8 -*-
"""Regression checks for the W4 measured metrics and v1.1 rule replay."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

import w1_data  # noqa: E402
from w4.retest.metrics import ratio  # noqa: E402
from w4.retest.rules_v1_1 import apply_rule_layer, apply_to_flat_row  # noqa: E402

EVAL = {x["uid"]: x for x in w1_data.EVAL}
DEV = {x["uid"]: x for x in w1_data.DEV}
EVAL_RESULT = json.loads((ROOT / "w4" / "results" / "evaluation.json").read_text(encoding="utf-8"))


def _hit(uid, **overrides):
    e = EVAL[uid]
    kwargs = {
        "raw_text": e["text"], "problem_type": e["typ"], "refund_risk": e["risk"],
        "owner_team": e["owner"], "group_id": e["gid"],
        "needs_human_review": False, "review_reasons": [],
    }
    kwargs.update(overrides)
    return apply_rule_layer(**kwargs)


def test_baseline_metrics_match_reported_eval():
    b = EVAL_RESULT["baseline"]
    assert (b["problem_type"]["hit"], b["refund_risk"]["hit"], b["owner_team"]["hit"], b["group_id"]["hit"]) == (120, 109, 118, 118)
    assert b["exact_all_fields"]["hit"] == 107
    assert b["high_risk"]["tp"] == 19 and b["high_risk"]["fp"] == 1 and b["high_risk"]["fn"] == 2
    assert b["high_risk"]["recall"]["pct"] == "90.48%"
    assert b["high_risk"]["precision"]["pct"] == "95.00%"
    assert b["review"]["flagged"] == 25
    assert len(b["review"]["errors_unflagged"]) == 9
    assert b["mismatch_count"] == 13


def test_rule_replay_metrics_and_unresolved_cases():
    a = EVAL_RESULT["rule_replay"]
    assert (a["problem_type"]["hit"], a["refund_risk"]["hit"], a["owner_team"]["hit"], a["group_id"]["hit"]) == (120, 117, 119, 119)
    assert a["exact_all_fields"]["hit"] == 116
    assert (a["high_risk"]["tp"], a["high_risk"]["fp"], a["high_risk"]["fn"]) == (21, 1, 0)
    assert a["high_risk"]["recall"]["pct"] == "100.00%"
    assert a["high_risk"]["precision"]["pct"] == "95.45%"
    assert a["review"]["flagged"] == 32
    assert len(a["review"]["errors_unflagged"]) == 2
    assert a["mismatch_uids"] == ["APP-021", "CS-004", "CS-011", "SAL-020"]
    assert a["fixed_uids"] == ["APP-027", "APP-028", "COM-005", "COM-015", "CS-001", "CS-002", "SAL-008", "SAL-015", "SAL-025"]


def test_rule_replay_never_turned_a_correct_value_wrong():
    allowed = {
        "R1_PAID_BUT_PENDING_HIGH": {"refund_risk": "高"},
        "R2_PURE_HOWTO_LOW": {"refund_risk": "低"},
        "R3_SERVICE_ONLY_LOW": {"refund_risk": "低"},
        "R4_MEMBER_PRICE_MEDIUM": {"refund_risk": "中"},
        "R5_PROMISED_GIFT_MEDIUM": {"refund_risk": "中"},
        "R6_FRESH_DELAY_MEDIUM": {"refund_risk": "中"},
        "R7_REFUND_ROUTE_TO_SERVICE": {"owner_team": "客服", "group_id": "G19"},
    }
    for change in EVAL_RESULT["replay_changes"]:
        assert change["rule_ids"]
        assert change["after_needs_review"] is True
        expected = change["baseline"].copy()
        for rid in change["rule_ids"]:
            expected.update(allowed[rid])
        assert change["after"] == expected
        assert change["after"] != change["baseline"]
        # every changed field was wrong in the baseline
        for f, v in change["after"].items():
            if v != change["baseline"][f]:
                assert change["baseline"][f] != change["gold"][f]


def test_rule_r1_paid_but_pending_is_high():
    assert _hit("CS-002", refund_risk="中")["rule_ids"] == ["R1_PAID_BUT_PENDING_HIGH"]
    # A pure question about how to pay is not a paid-but-pending case.
    assert "R1_PAID_BUT_PENDING_HIGH" not in _hit("CS-002", refund_risk="中", raw_text="请问怎么支付？")["rule_ids"]


def test_rule_r2_only_howto_question_without_loss():
    out = _hit("COM-005", refund_risk="中")
    assert out["rule_ids"] == ["R2_PURE_HOWTO_LOW"]
    assert out["refund_risk"] == "低" and out["needs_human_review"] is True
    assert "R2_PURE_HOWTO_LOW" not in _hit("COM-005", refund_risk="中", raw_text="自动续费怎么关？已经扣了三个月的钱。")["rule_ids"]


def test_rule_r3_service_only():
    assert _hit("SAL-015", refund_risk="中")["rule_ids"] == ["R3_SERVICE_ONLY_LOW"]
    assert "R3_SERVICE_ONLY_LOW" not in _hit("SAL-015", refund_risk="中", raw_text=EVAL["SAL-015"]["text"] + " 我要求退款。")["rule_ids"]


def test_rules_r4_to_r6_narrow_positive_cases():
    assert _hit("APP-027", refund_risk="低")["rule_ids"] == ["R4_MEMBER_PRICE_MEDIUM"]
    assert _hit("APP-028", refund_risk="低")["rule_ids"] == ["R5_PROMISED_GIFT_MEDIUM"]
    assert _hit("CS-001", refund_risk="低")["rule_ids"] == ["R6_FRESH_DELAY_MEDIUM"]


def test_rule_r7_reroutes_refund_request():
    out = _hit("SAL-025", owner_team="销售", group_id="G18")
    assert out["rule_ids"] == ["R7_REFUND_ROUTE_TO_SERVICE"]
    assert out["owner_team"] == "客服" and out["group_id"] == "G19"
    # Not triggered for a genuine procurement quote.
    assert "R7_REFUND_ROUTE_TO_SERVICE" not in _hit("SAL-025", owner_team="销售", group_id="G18", raw_text="客户询价 50 箱，请发报价单和合同模板。")["rule_ids"]


def test_rule_layer_marks_review_and_keeps_task_type():
    for e in w1_data.EVAL:
        out = apply_to_flat_row({
            "raw_text": e["text"], "ai_problem_type": e["typ"], "ai_refund_risk": e["risk"],
            "ai_owner_team": e["owner"], "ai_group_id": e["gid"],
            "ai_review_reasons": "", "ai_needs_human_review": False,
        })
        assert out["problem_type"] == e["typ"]
        assert out["group_id"] in {g[0] for g in w1_data.GROUPS}
        if out["rule_ids"]:
            assert out["needs_human_review"] is True
            assert out["review_reasons"]


def test_dev20_is_unchanged_by_rules_and_probe_is_real_dify():
    d = EVAL_RESULT["dev20"]
    assert d["baseline"]["mismatch_uids"] == ["SAL-D04"]
    assert d["after_rule_replay"]["mismatch_uids"] == ["SAL-D04"]
    assert d["after_rule_replay"]["exact_all_fields"]["hit"] == 19
    assert not any(x["rules"] for x in d["details"])
    assert d["latency"]["successes"] == 20 and d["latency"]["failed"] == 0
    assert d["latency"]["request_count"] == 20
    assert d["latency"]["sum_request_latency_seconds"] == 56.73
    # machine timing only: not a human timing experiment
    assert "not_measured" in EVAL_RESULT["acceptance"]["timing"]


def test_badcase_taxonomy_covers_13_real_errors():
    b = EVAL_RESULT["badcase_summary"]
    assert b["total"] == 13 and b["fixed_by_rule_replay"] == 9 and b["open_for_adjudication"] == 4
    assert b["by_category"]["边界模糊"] == 4
    assert b["by_category"]["语义误判"] == 2
    assert b["by_category"]["规则冲突"] == 3
    assert b["by_category"]["风险漏判"] == 2
    assert b["by_category"]["分派歧义"] == 2
    assert b["by_module"] == {"退款风险": 11, "责任团队": 2}
    assert b["dev20_new_conflict"] == "SAL-D04"


def test_wilson_interval_and_percentages_are_sane():
    r = ratio(19, 21)
    assert r["pct"] == "90.48%"
    lo, hi = r["wilson95"]
    assert 0 <= lo < 19 / 21 < hi <= 1
    assert ratio(0, 0)["rate"] is None
    assert ratio(120, 120)["pct"] == "100.00%"
