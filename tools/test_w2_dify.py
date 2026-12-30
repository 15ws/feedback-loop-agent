# -*- coding: utf-8 -*-
"""W2 Dify 工作流自测：生成物结构、Prompt 关键项、代码节点解析/校验、可选 JSON Schema。"""
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import yaml

BASE = Path(__file__).resolve().parent.parent
DIFY = BASE / "w2" / "dify"
sys.path.insert(0, str(BASE / "tools"))
import w1_data as d  # noqa: E402

passed = 0


def check(cond, msg):
    global passed
    if not cond:
        raise AssertionError("FAIL: " + msg)
    passed += 1
    print("PASS:", msg)


def load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    yml_path = DIFY / "feedback_workflow_v1.0.yml"
    dsl = yaml.safe_load(yml_path.read_text(encoding="utf-8"))
    check(dsl["version"] == "0.7.0" and dsl["kind"] == "app", "DSL version 0.7.0 / kind app")
    nodes = {n["id"]: n for n in dsl["workflow"]["graph"]["nodes"]}
    check(list(nodes) == ["start", "normalize", "classify", "parse_validate", "end"], "5 nodes in expected order")
    check(nodes["classify"]["data"]["type"] == "llm" and nodes["classify"]["data"]["model"]["provider"] == "langgenius/openai/openai",
          "LLM node uses OpenAI provider (model can be swapped on import)")
    edges = dsl["workflow"]["graph"]["edges"]
    check(len(edges) == 4, "4 edges")
    pairs = {(e["source"], e["target"]) for e in edges}
    check(pairs == {("start", "normalize"), ("normalize", "classify"), ("classify", "parse_validate"), ("parse_validate", "end")},
          "linear graph start → normalize → classify → parse_validate → end")
    # selector references
    for n in dsl["workflow"]["graph"]["nodes"]:
        data = n["data"]
        for v in data.get("variables", []):
            if isinstance(v, dict) and "value_selector" in v:
                sel = v["value_selector"]
                check(len(sel) == 2 and sel[0] in nodes, "selector node exists: %s.%s" % (sel[0], sel[1]))
        if data["type"] == "end":
            for out in data.get("outputs", []):
                sel = out["value_selector"]
                check(len(sel) == 2 and sel[0] in nodes and sel[1] in nodes[sel[0]]["data"].get("outputs", {}) or sel[1] == "text" and nodes["classify"]["data"]["type"] == "llm",
                      "end output selector resolves: %s" % out["variable"])

    prompt = (DIFY / "prompts" / "system_v1.0.md").read_text(encoding="utf-8")
    check(all(g[0] in prompt for g in d.GROUPS), "system prompt includes all 31 group ids")
    check(all(t[1] in prompt for t in d.TYPES), "system prompt includes all 7 type names")
    check("G99" not in prompt, "system prompt has no invented group G99")
    check("example" in prompt.lower() or "少样本" in prompt, "system prompt has few-shot section")
    check("<<TYPES>>" not in prompt and "<<GROUPS>>" not in prompt and "<<FEW_SHOTS>>" not in prompt, "no leftover placeholders")
    check(prompt.count("```") == 0, "prompt has no Markdown code fences that would confuse strict JSON output")
    user_prompt = (DIFY / "prompts" / "user_v1.0.md").read_text(encoding="utf-8")
    check("{{#start.channel#}}" in user_prompt and "{{#normalize.clean_text#}}" in user_prompt and "{{#start.feedback_uid#}}" in user_prompt,
          "user prompt placeholders bound to actual node variables")

    schema = json.loads((DIFY / "ai_output_schema_v1.0.json").read_text(encoding="utf-8"))
    check(schema["required"] == ["problem_type", "refund_risk", "owner_team", "group_id", "confidence", "evidence_quote", "needs_human_review", "review_reasons"],
          "JSON schema required fields exact")
    check(schema["properties"]["group_id"]["enum"] == [g[0] for g in d.GROUPS], "schema group enum matches 31 groups")

    norm = load_mod("normalize_input_v1", DIFY / "code" / "normalize_input_v1.py")
    pv = load_mod("parse_validate_v1", DIFY / "code" / "parse_validate_v1.py")

    r = norm.main(" APP-001 ", " 应用商店评论 ", "  更新到 5.2 之后一打开就闪退。  ")
    check(r["clean_text"] == "更新到 5.2 之后一打开就闪退。" and r["input_ok"] == "true" and r["input_issue"] == "",
          "normalize strips text and validates good input")
    r = norm.main("", "未知渠道", "   ")
    check(r["input_ok"] == "false" and "feedback_uid" in r["input_issue"] and "channel" in r["input_issue"] and "raw_text" in r["input_issue"],
          "normalize flags empty uid / bad channel / empty text")

    def obj(**kw):
        base = {
            "problem_type": "性能与稳定性", "refund_risk": "低", "owner_team": "产品",
            "group_id": "G13", "confidence": 0.9,
            "evidence_quote": "最近打开 App 要等好几秒，有时直接白屏。",
            "needs_human_review": False, "review_reasons": [],
        }
        base.update(kw)
        return base

    raw = "最近打开 App 要等好几秒，有时直接白屏。"
    res = pv.main(json.dumps(obj(), ensure_ascii=False), "APP-D01", "应用商店评论", raw)
    check(res["parse_status"] == "ok" and res["problem_type"] == "性能与稳定性" and res["group_id"] == "G13",
          "parse_validate accepts a valid low-risk result")
    check(res["needs_human_review"] is False and res["evidence_verified"] is True and res["review_reasons"] == "",
          "confident, verified, low-risk result does not force human review")
    j = json.loads(res["result_json"])
    check(j["group_title"] == "卡顿 / 加载慢 / 白屏" and j["feedback_uid"] == "APP-D01", "result_json has derived group_title + uid")

    fenced = "```json\n" + json.dumps(obj(), ensure_ascii=False) + "\n```"
    res_f = pv.main(fenced, "APP-D01", "应用商店评论", raw)
    check(res_f["parse_status"] == "ok", "parser strips a Markdown JSON fence")

    res_hi = pv.main(json.dumps(obj(problem_type="支付与退款", refund_risk="高", owner_team="客服", group_id="G02",
                                     confidence=0.95, evidence_quote="会员费被扣了两次，赶紧退我一份。", review_reasons=["已明确要求退款"]), ensure_ascii=False),
                     "APP-D05", "应用商店评论", "会员费被扣了两次，赶紧退我一份。")
    check(res_hi["parse_status"] == "ok" and res_hi["needs_human_review"] is True, "high refund risk always forces human review")
    check("高风险退款必须先人工复核" in res_hi["review_reasons"], "high-risk review reason recorded")

    res_low = pv.main(json.dumps(obj(confidence=0.65), ensure_ascii=False), "APP-D01", "应用商店评论", raw)
    check(res_low["needs_human_review"] is True and "0.65" in res_low["review_reasons"], "confidence < 0.70 forces human review")

    res_ev = pv.main(json.dumps(obj(evidence_quote="这句话不在原文里"), ensure_ascii=False), "APP-D01", "应用商店评论", raw)
    check(res_ev["parse_status"] == "ok" and res_ev["evidence_verified"] is False and res_ev["needs_human_review"] is True,
          "unverified evidence quote keeps JSON but forces human review")

    # G03 = 功能缺陷（产品）组，与默认的 problem_type=性能与稳定性（产品）主类型不一致
    res_mis = pv.main(json.dumps(obj(group_id="G03"), ensure_ascii=False), "APP-D01", "应用商店评论", raw)
    check(res_mis["parse_status"] == "ok" and res_mis["needs_human_review"] is True and "主类型" in res_mis["review_reasons"],
          "group-type mismatch is flagged for human review (no silent accept)")
    res_owner_mis = pv.main(json.dumps(obj(owner_team="运营"), ensure_ascii=False), "APP-D01", "应用商店评论", raw)
    check(res_owner_mis["parse_status"] == "ok" and res_owner_mis["needs_human_review"] is True and "主责" in res_owner_mis["review_reasons"],
          "group-owner mismatch is flagged for human review")

    for label, bad, status in [
        ("malformed JSON", "{not json", "invalid_json"),
        ("empty output", "", "invalid_json"),
        ("missing field", json.dumps({k: v for k, v in obj().items() if k != "refund_risk"}, ensure_ascii=False), "schema_error"),
        ("unknown group", json.dumps(obj(group_id="G99"), ensure_ascii=False), "schema_error"),
        ("bad enum", json.dumps(obj(problem_type="其他"), ensure_ascii=False), "schema_error"),
        ("bad confidence type", json.dumps(obj(confidence="0.9"), ensure_ascii=False), "schema_error"),
        ("confidence out of range", json.dumps(obj(confidence=1.3), ensure_ascii=False), "schema_error"),
        ("extra top-level key", json.dumps(obj(extra="x"), ensure_ascii=False), "schema_error"),
        ("needs_human_review not bool", json.dumps(obj(needs_human_review="false"), ensure_ascii=False), "schema_error"),
        ("review_reasons wrong type", json.dumps(obj(review_reasons="无"), ensure_ascii=False), "schema_error"),
    ]:
        r = pv.main(bad, "APP-D01", "应用商店评论", raw)
        check(r["parse_status"] == status and r["needs_human_review"] is True, "rejects / queues: %s -> %s" % (label, status))

    r_in = pv.main(json.dumps(obj(), ensure_ascii=False), "APP-D01", "应用商店评论", "   ")
    check(r_in["parse_status"] == "invalid_input", "empty raw_text rejected as invalid_input")

    res_ws = pv.main(json.dumps(obj(evidence_quote="最近打开  App  要等好几秒，有时直接白屏。"), ensure_ascii=False), "APP-D01", "应用商店评论", raw)
    check(res_ws["evidence_verified"] is True, "evidence check tolerates whitespace differences")

    if "jsonschema" in sys.modules or True:
        try:
            import jsonschema
            jsonschema.Draft202012Validator.check_schema(schema)
            for o in [obj(), obj(problem_type="支付与退款", refund_risk="高", owner_team="客服", group_id="G02",
                                 evidence_quote="会员费被扣了两次，赶紧退我一份。", review_reasons=["已明确要求退款"])]:
                jsonschema.validate(o, schema)
            check(True, "JSON schema compiles and sample outputs conform (jsonschema)")
        except ImportError:
            print("SKIP: jsonschema not installed; schema checks limited to manual enums")

    validator = Path(__import__("tempfile").gettempdir()) / "dify-dsl-ref" / "scripts" / "validate_dsl.py"
    if validator.exists():
        cp = subprocess.run([sys.executable, str(validator), "--dify-version", "1.18", "--target-version", "0.7.0", "--strict", str(yml_path)],
                            text=True, capture_output=True)
        print(cp.stdout.strip())
        if cp.returncode != 0:
            print(cp.stderr.strip())
        check(cp.returncode == 0, "Dify official-style DSL validator 0.7.0 strict passes")
    else:
        print("SKIP: local Dify DSL validator not present; documented external check only")

    print("W2 DIFY TESTS ALL PASSED (%d checks)" % passed)


if __name__ == "__main__":
    main()
