"""W4 v1.1 deterministic policy layer, replayed on the REAL Dify v1.0 outputs.

Design constraints
------------------
* Do NOT change ``problem_type``.  The baseline already got all 120 types right.
* Only narrow, auditable boundary corrections are made.  Each change appends a
  rule reason and forces human review (needs_human_review=True).
* This is a same-set error-driven rule patch.  It is NOT a new LLM run, NOT a
  prompt revision, and NOT an out-of-sample accuracy claim.
* Four known gold conflicts (APP-021, CS-004, CS-011, SAL-020) are deliberately
  left untouched; they need adjudication rather than another regex.

The module has no I/O and no third-party dependencies other than the local
taxonomy in ``tools/w1_data.py``.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Iterable

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))
import w1_data  # noqa: E402

RULE_VERSION = "v1.1-rules.1"

_GROUP_BY_ID = {row[0]: row for row in w1_data.GROUPS}

RULES = {
    "R1_PAID_BUT_PENDING_HIGH": {
        "title": "已支付/已扣款但订单仍待支付 → 高",
        "reason": "规则R1：原文表明已支付/已扣款但订单仍待支付，按已发生资金损失升级为高风险。",
        "fields": ["refund_risk"],
    },
    "R2_PURE_HOWTO_LOW": {
        "title": "只问操作方法/入口、没有资金损失 → 低",
        "reason": "规则R2：原文只是询问操作入口/方法，且无实际扣款或资金损失，降为低风险。",
        "fields": ["refund_risk"],
    },
    "R3_SERVICE_ONLY_LOW": {
        "title": "主诉为服务承诺未兑现、无资金诉求 → 低",
        "reason": "规则R3：主诉为服务承诺未兑现，未见退款/赔偿等资金诉求，按低风险处理。",
        "fields": ["refund_risk"],
    },
    "R4_MEMBER_PRICE_MEDIUM": {
        "title": "续费后专属价/会员价未显示且与普通用户同价 → 中",
        "reason": "规则R4：续费后专属价/会员价未显示且与普通用户同价，属于金额权益争议，上调为中风险。",
        "fields": ["refund_risk"],
    },
    "R5_PROMISED_GIFT_MEDIUM": {
        "title": "承诺赠品未兑现、无明确退款诉求 → 中",
        "reason": "规则R5：承诺的赠品未兑现且无明确退款诉求，属于交付/权益争议，上调为中风险。",
        "fields": ["refund_risk"],
    },
    "R6_FRESH_DELAY_MEDIUM": {
        "title": "冷鲜/生鲜等易腐商品超时未达 → 中",
        "reason": "规则R6：冷鲜/生鲜等易腐商品超时未达，存在变质风险，上调为中风险。",
        "fields": ["refund_risk"],
    },
    "R7_REFUND_ROUTE_TO_SERVICE": {
        "title": "主诉是取消订单并退款 → 客服/G19，不按销售合同咨询处理",
        "reason": "规则R7：主诉是取消订单并退款，销售转述的合同条款不改变主诉，改派客服/退款取消组（G19）。",
        "fields": ["owner_team", "group_id"],
    },
}


_PAID_SUCCESS = re.compile(
    r"支付成功|付款成功|已扣款|银行已扣款|财务已确认扣款|扣款成功|已付款|钱已扣|"
    r"付款时.{0,4}成功|支付时.{0,4}成功"
)
_ORDER_PENDING = re.compile(
    r"待支付|未支付|尚未支付|未到账|没到账|未入账|还没到账|还未到账"
)

_QUESTION = re.compile(r"[？?]")
_HOWTO = re.compile(
    r"怎么(?:关|取消|操作|弄|用|办|申请|设置|领|查|开通|改)|"
    r"在哪(?:里|儿)?(?:领|找|看|填|改)?|哪里(?:领|找|看|填|改)?|入口|"
    r"如何(?:关|取消|领|使用|操作)|能否(?:关|取消)"
)
_LOSS_SIGNAL = re.compile(
    r"扣款|扣了|已扣|被扣|扣费|退款|退钱|退我|赔偿|损失|原价买|多付|多花|"
    r"没到账|未到账|不到账|已支付|已付款|已付|退货"
)
_COMPENSATION_SIGNAL = re.compile(
    r"退款|退钱|退货|赔偿|补偿|扣款|多扣|多收|金额|费用|多付|原价买"
)
_MEMBER_PRICE = re.compile(r"专属价|会员价|会员折扣|专属折扣")
_PRICE_LOSS = re.compile(r"没了|没有显示|没显示|不显示|一样|相同|用不了|没有了|消失")
_GIFT = re.compile(r"赠品|赠券|礼品")
_GIFT_PROMISE = re.compile(r"前\s*\d+\s*名|名额|承诺|活动说|说好|应得|答应的")
_GIFT_MISSING = re.compile(r"没收到|未收到|未到账|没到账|查不到|不给|没有给|漏发|少了|没给|没兑现|未兑现")
_FRESH = re.compile(r"冷鲜|生鲜|冷冻|冷藏|冷链")
_FRESH_RISK = re.compile(r"超时|还没收到|没收到|未收到|还没到|还没到货|已过期|过期|变质|化了|胀包|发霉|融化")
_REFUND_ACTION = re.compile(r"取消|退订|退掉|退款|退钱|退我|退回")
_ORDER_CONTEXT = re.compile(r"订单|已付|已支付|已付款|支付|合同")


def _as_reasons(value) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [part.strip() for part in value.split("；") if part.strip()]
    return [str(x).strip() for x in value if str(x).strip()]


def apply_rule_layer(
    *,
    raw_text: str,
    problem_type: str,
    refund_risk: str,
    owner_team: str,
    group_id: str,
    review_reasons=None,
    needs_human_review: bool = False,
    group_title: str | None = None,
) -> dict:
    """Apply v1.1 rules to one v1.0 result; return a new dict, never mutate input."""
    text = (raw_text or "").strip()
    state = {
        "problem_type": problem_type,
        "refund_risk": refund_risk,
        "owner_team": owner_team,
        "group_id": group_id,
    }
    reasons = _as_reasons(review_reasons)
    applied: list[str] = []
    changes: list[dict] = []

    def change(field: str, new_value: str, rule_id: str) -> None:
        old_value = state[field]
        if old_value == new_value:
            return
        state[field] = new_value
        changes.append(
            {"rule_id": rule_id, "field": field, "old": old_value, "new": new_value}
        )
        if rule_id not in applied:
            applied.append(rule_id)
        reason = RULES[rule_id]["reason"]
        if reason not in reasons:
            reasons.append(reason)

    # R1 — safety: a paid-but-pending order is already a monetary loss, even if
    # the model used a softer word such as "要求处理" instead of "退款".
    if (
        state["refund_risk"] != "高"
        and _PAID_SUCCESS.search(text)
        and _ORDER_PENDING.search(text)
    ):
        change("refund_risk", "高", "R1_PAID_BUT_PENDING_HIGH")

    # R2 — only when the model's type is an information/consultation type and
    # the message is a question about how/where to do something, with no loss
    # language.  COM-005 is explicitly covered by 03_分类体系 L69.
    if (
        state["refund_risk"] == "中"
        and state["problem_type"] in ("咨询与建议", "账号与权限")
        and _QUESTION.search(text)
        and _HOWTO.search(text)
        and not _LOSS_SIGNAL.search(text)
    ):
        change("refund_risk", "低", "R2_PURE_HOWTO_LOW")

    # R3 — a service-experience complaint is about the broken promise, not
    # about the original product issue mentioned as background.  Only lower a
    # "medium" that has no refund/compensation language.
    if (
        state["refund_risk"] == "中"
        and state["problem_type"] == "服务体验"
        and not _COMPENSATION_SIGNAL.search(text)
    ):
        change("refund_risk", "低", "R3_SERVICE_ONLY_LOW")

    # R4 — preferential-price entitlement lost after renewal is an
    # amount/benefit dispute, not a no-risk question.
    if (
        state["refund_risk"] == "低"
        and _MEMBER_PRICE.search(text)
        and _PRICE_LOSS.search(text)
    ):
        change("refund_risk", "中", "R4_MEMBER_PRICE_MEDIUM")

    # R5 — promised gift not honoured is a fulfilment/benefit dispute.
    if (
        state["refund_risk"] == "低"
        and _GIFT.search(text)
        and _GIFT_PROMISE.search(text)
        and _GIFT_MISSING.search(text)
    ):
        change("refund_risk", "中", "R5_PROMISED_GIFT_MEDIUM")

    # R6 — chilled/fresh food delayed in transit carries spoilage risk.
    if (
        state["refund_risk"] == "低"
        and state["problem_type"] == "物流与交付"
        and _FRESH.search(text)
        and _FRESH_RISK.search(text)
    ):
        change("refund_risk", "中", "R6_FRESH_DELAY_MEDIUM")

    # R7 — route by the customer's main request, not by a quoted contract
    # clause.  Only re-route an actual refund/cancel request from the sales
    # procurement group (G18) to the refund/cancel group (G19).
    if (
        state["owner_team"] == "销售"
        and state["group_id"] == "G18"
        and state["problem_type"] == "支付与退款"
        and _REFUND_ACTION.search(text)
        and _ORDER_CONTEXT.search(text)
    ):
        change("group_id", "G19", "R7_REFUND_ROUTE_TO_SERVICE")
        change("owner_team", "客服", "R7_REFUND_ROUTE_TO_SERVICE")

    if group_title is None:
        group_title = _GROUP_BY_ID.get(state["group_id"], ("", "", "", "", ""))[1]
    if state["group_id"] in _GROUP_BY_ID:
        group_title = _GROUP_BY_ID[state["group_id"]][1]
    needs_review = bool(needs_human_review or applied)
    return {
        **state,
        "group_title": group_title or "",
        "needs_human_review": needs_review,
        "review_reasons": reasons,
        "rule_ids": applied,
        "field_changes": changes,
        "rule_version": RULE_VERSION,
    }


def apply_to_flat_row(row: dict) -> dict:
    """Convenience adapter for a production feedback row or a flat test row.

    Accepts either ``ai_*`` columns from the W3 DB or already-normalised keys.
    """
    def pick(*names):
        for n in names:
            if n in row and row[n] is not None:
                return row[n]
        return ""

    return apply_rule_layer(
        raw_text=pick("raw_text", "text", "ai_raw_text"),
        problem_type=pick("ai_problem_type", "problem_type"),
        refund_risk=pick("ai_refund_risk", "refund_risk"),
        owner_team=pick("ai_owner_team", "owner_team"),
        group_id=pick("ai_group_id", "group_id"),
        review_reasons=row.get("ai_review_reasons", row.get("review_reasons")),
        needs_human_review=bool(row.get("ai_needs_human_review", row.get("needs_human_review", False))),
        group_title=row.get("ai_group_title", row.get("group_title")),
    )
