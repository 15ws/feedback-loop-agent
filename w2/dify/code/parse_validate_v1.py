# -*- coding: utf-8 -*-
"""Dify 代码节点：解析并校验 LLM 的 JSON 输出。由 tools/build_w2_dify.py 生成，请勿手改。"""
import json
import re

TYPES = ['功能缺陷', '性能与稳定性', '支付与退款', '账号与权限', '物流与交付', '服务体验', '咨询与建议']
RISKS = ['高', '中', '低']
OWNERS = ['产品', '运营', '客服', '销售', '待确认']
CHANNELS = ['应用商店评论', '客服工单', '社群问卷', '销售/客户成功']
GROUPS = {'G01': {'title': '闪退 / 崩溃打不开', 'type': '性能与稳定性', 'owner': '产品'}, 'G02': {'title': '重复扣款 / 支付状态异常', 'type': '支付与退款', 'owner': '客服'}, 'G03': {'title': '优惠券不可用 / 显示异常', 'type': '功能缺陷', 'owner': '产品'}, 'G04': {'title': '自动续费争议', 'type': '支付与退款', 'owner': '客服'}, 'G05': {'title': '发货/配送超时、生鲜变质', 'type': '物流与交付', 'owner': '客服'}, 'G06': {'title': '少发漏发 / 错发 / 赠品未到', 'type': '物流与交付', 'owner': '客服'}, 'G07': {'title': '破损 / 漏液 / 包装差', 'type': '物流与交付', 'owner': '客服'}, 'G08': {'title': '客服响应慢 / 态度差', 'type': '服务体验', 'owner': '客服'}, 'G09': {'title': '验证码收不到 / 登录失败', 'type': '账号与权限', 'owner': '产品'}, 'G10': {'title': '搜索结果不相关', 'type': '功能缺陷', 'owner': '产品'}, 'G11': {'title': '积分规则咨询', 'type': '咨询与建议', 'owner': '运营'}, 'G12': {'title': '物流信息不更新', 'type': '物流与交付', 'owner': '客服'}, 'G13': {'title': '卡顿 / 加载慢 / 白屏', 'type': '性能与稳定性', 'owner': '产品'}, 'G14': {'title': '会员权益未到账/不可用', 'type': '账号与权限', 'owner': '客服'}, 'G15': {'title': '功能建议（新功能/体验优化）', 'type': '咨询与建议', 'owner': '产品'}, 'G16': {'title': '操作咨询（怎么用/入口在哪）', 'type': '咨询与建议', 'owner': '客服'}, 'G17': {'title': '活动规则看不懂', 'type': '咨询与建议', 'owner': '运营'}, 'G18': {'title': '企业采购/合同/报价咨询', 'type': '咨询与建议', 'owner': '销售'}, 'G19': {'title': '退款/取消进度慢', 'type': '支付与退款', 'owner': '客服'}, 'G20': {'title': '发票开具 / 改开', 'type': '咨询与建议', 'owner': '客服'}, 'G21': {'title': '账号异常登录 / 安全', 'type': '账号与权限', 'owner': '产品'}, 'G22': {'title': '服务承诺未兑现（未回电）', 'type': '服务体验', 'owner': '客服'}, 'G23': {'title': '改版后功能难找/入口变化', 'type': '咨询与建议', 'owner': '产品'}, 'G24': {'title': '地址 / 订单信息异常', 'type': '功能缺陷', 'owner': '产品'}, 'G25': {'title': '在线客服入口异常', 'type': '功能缺陷', 'owner': '产品'}, 'G26': {'title': '个人信息 / 手机号异常', 'type': '账号与权限', 'owner': '产品'}, 'G27': {'title': '企业账号无法登录 / 未认证', 'type': '账号与权限', 'owner': '产品'}, 'G28': {'title': '配送方式 / 配送时间不符', 'type': '物流与交付', 'owner': '客服'}, 'G29': {'title': '企业福利页报错', 'type': '功能缺陷', 'owner': '产品'}, 'G30': {'title': '企业后台导出失败', 'type': '功能缺陷', 'owner': '产品'}, 'G31': {'title': '积分兑换库存异常', 'type': '功能缺陷', 'owner': '产品'}}
REVIEW_THRESHOLD = 0.70
MAX_QUOTE_LENGTH = 80
MAX_REASONS = 5
REQUIRED = [
    "problem_type",
    "refund_risk",
    "owner_team",
    "group_id",
    "confidence",
    "evidence_quote",
    "needs_human_review",
    "review_reasons",
]


def _fail(status, errors, uid, channel):
    """返回一个可进异常队列的结构；不伪装成成功结果。"""
    payload = {
        "parse_status": status,
        "feedback_uid": uid,
        "channel": channel,
        "validation_errors": errors,
    }
    return {
        "parse_status": status,
        "result_json": json.dumps(payload, ensure_ascii=False),
        "problem_type": "",
        "refund_risk": "",
        "owner_team": "",
        "group_id": "",
        "group_title": "",
        "confidence": 0.0,
        "needs_human_review": True,
        "evidence_quote": "",
        "evidence_verified": False,
        "review_reasons": "；".join(errors),
        "validation_errors": "；".join(errors),
    }


def _extract_json(raw):
    text = str(raw or "").strip().replace("\ufeff", "")
    if not text:
        return None, "模型返回为空"
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].strip().lower() in ("```", "```json"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    try:
        return json.loads(text), None
    except Exception:
        pass
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end > start:
        try:
            return json.loads(text[start:end + 1]), None
        except Exception as exc:
            return None, "JSON 解析失败：%s" % str(exc)[:120]
    return None, "输出不是合法 JSON 对象"


def main(llm_output: str, feedback_uid: str, channel: str, raw_text: str) -> dict:
    uid = str(feedback_uid or "").strip()
    chan = str(channel or "").strip()
    text = str(raw_text or "").replace("\ufeff", "").strip()

    input_errors = []
    if not uid:
        input_errors.append("feedback_uid 为空")
    if chan not in CHANNELS:
        input_errors.append("channel 不在允许取值内")
    if not text:
        input_errors.append("raw_text 去空白后为空")
    if input_errors:
        return _fail("invalid_input", input_errors, uid, chan)

    data, err = _extract_json(llm_output)
    if err:
        return _fail("invalid_json", [err], uid, chan)
    if not isinstance(data, dict):
        return _fail("invalid_json", ["输出根节点必须是 JSON 对象"], uid, chan)

    missing = [k for k in REQUIRED if k not in data]
    extra = sorted(k for k in data.keys() if k not in REQUIRED)
    errors = []
    if missing:
        errors.append("缺少必填字段：" + "、".join(missing))
    if extra:
        errors.append("包含未知字段：" + "、".join(extra))
    if errors:
        return _fail("schema_error", errors, uid, chan)

    ptype = data.get("problem_type")
    risk = data.get("refund_risk")
    owner = data.get("owner_team")
    gid = data.get("group_id")
    confidence = data.get("confidence")
    quote = data.get("evidence_quote")
    model_flag = data.get("needs_human_review")
    raw_reasons = data.get("review_reasons")

    if not isinstance(ptype, str) or ptype not in TYPES:
        errors.append("problem_type 不在 7 个允许值内")
    if not isinstance(risk, str) or risk not in RISKS:
        errors.append("refund_risk 不在 高/中/低 内")
    if not isinstance(owner, str) or owner not in OWNERS:
        errors.append("owner_team 不在 5 个允许值内")
    if not isinstance(gid, str) or gid not in GROUPS:
        errors.append("group_id 不在已登记组 G01–G31 内")
    if isinstance(confidence, bool) or not isinstance(confidence, (int, float)):
        errors.append("confidence 必须是 0~1 数字")
        confidence = None
    else:
        confidence = round(float(confidence), 2)
        if confidence < 0 or confidence > 1:
            errors.append("confidence 必须在 0~1 之间")
    if not isinstance(quote, str):
        errors.append("evidence_quote 必须是字符串")
        quote = ""
    elif len(quote) > MAX_QUOTE_LENGTH:
        errors.append("evidence_quote 超过 %d 字" % MAX_QUOTE_LENGTH)
    if not isinstance(model_flag, bool):
        errors.append("needs_human_review 必须是布尔值")
    if not isinstance(raw_reasons, list) or any(not isinstance(x, str) for x in raw_reasons):
        errors.append("review_reasons 必须是字符串数组")
        raw_reasons = []
    elif len(raw_reasons) > MAX_REASONS:
        errors.append("review_reasons 最多 %d 条" % MAX_REASONS)

    if errors:
        return _fail("schema_error", errors, uid, chan)

    quote = quote.strip().strip("\"“”「」'")
    compact_text = re.sub(r"\s+", " ", text).strip()
    compact_quote = re.sub(r"\s+", " ", quote).strip()
    evidence_verified = bool(compact_quote) and compact_quote in compact_text

    group = GROUPS[gid]
    reasons = []
    if model_flag:
        reasons.append("模型标记需人工复核")
    for r in raw_reasons:
        r = r.strip()
        if r and r not in reasons:
            reasons.append(r)
    if risk == "高":
        reasons.append("高风险退款必须先人工复核")
    if owner == "待确认":
        reasons.append("责任团队待确认，需人工分派")
    if confidence < REVIEW_THRESHOLD:
        reasons.append("置信度 %.2f 低于 %.2f" % (confidence, REVIEW_THRESHOLD))
    if not evidence_verified:
        reasons.append("证据引文未能在原文中核验")
    if group["type"] != ptype:
        reasons.append("组 %s 主类型为%s，与 problem_type=%s 不一致" % (gid, group["type"], ptype))
    if group["owner"] != owner:
        reasons.append("组 %s 主责为%s，与 owner_team=%s 不一致" % (gid, group["owner"], owner))

    # 去重（保留首次出现顺序）
    deduped = []
    for r in reasons:
        if r and r not in deduped:
            deduped.append(r)

    result = {
        "parse_status": "ok",
        "feedback_uid": uid,
        "channel": chan,
        "problem_type": ptype,
        "refund_risk": risk,
        "owner_team": owner,
        "group_id": gid,
        "group_title": group["title"],
        "confidence": confidence,
        "evidence_quote": quote,
        "evidence_verified": evidence_verified,
        "needs_human_review": bool(deduped),
        "review_reasons": deduped,
    }
    return {
        "parse_status": "ok",
        "result_json": json.dumps(result, ensure_ascii=False),
        "problem_type": ptype,
        "refund_risk": risk,
        "owner_team": owner,
        "group_id": gid,
        "group_title": group["title"],
        "confidence": confidence,
        "needs_human_review": bool(deduped),
        "evidence_quote": quote,
        "evidence_verified": evidence_verified,
        "review_reasons": "；".join(deduped),
        "validation_errors": "",
    }
