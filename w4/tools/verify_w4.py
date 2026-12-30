#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""W4 final acceptance checks (read-only).

Checks the machine-readable metrics, the filled EVAL workbook, the production
SQLite evidence, the two blank timing workbooks, the one-page PDF structure,
key README statements and relative Markdown links.

Run from anywhere:
    python -X utf8 w4/tools/verify_w4.py
"""
from __future__ import annotations

import json
import re
import sqlite3
import sys
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[2]
W4 = ROOT / "w4"

PASS = 0
FAILURES: list[str] = []


def ok(condition: bool, label: str) -> None:
    global PASS
    if condition:
        PASS += 1
        print(f"PASS  {label}")
    else:
        FAILURES.append(label)
        print(f"FAIL  {label}")


def near(actual, expected, tol: float = 1e-6) -> bool:
    return actual is not None and abs(float(actual) - float(expected)) <= tol


def metric(block: dict, name: str, hit: int, n: int, label: str) -> None:
    m = block[name]
    ok(m["hit"] == hit and m["n"] == n, f"{label} {name}={m['hit']}/{m['n']}（期望 {hit}/{n}）")
    if m["n"]:
        ok(near(m["rate"], m["hit"] / m["n"]), f"{label} {name} rate 与 hit/n 一致")


def main() -> int:
    # ---- 1. Files exist -------------------------------------------------
    docs = [
        "w4/README.md",
        "w4/W4_评测报告_v1.0.md",
        "w4/W4_badcase分析_v1.0.md",
        "w4/W4_prompt改动建议_v1.1.md",
        "w4/W4_计时实验操作包.md",
        "w4/W4_case_study_1page.md",
        "w4/W4_case_study_1page.html",
        "w4/W4_case_study_1page.pdf",
        "w4/results/evaluation.json",
        "w4/results/W4_评测实测_v1.0.xlsx",
        "w4/results/dev20_dify_v1.0.json",
        "w4/results/pytest_w3_w4.txt",
        "w4/timing/W4_计时实验_纯人工_120.xlsx",
        "w4/timing/W4_计时实验_AI辅助_120.xlsx",
        "w4/tools/verify_w4.py",
    ]
    missing = [rel for rel in docs if not (ROOT / rel).is_file() or (ROOT / rel).stat().st_size == 0]
    ok(not missing, f"W4 交付文件齐全（{len(docs)} 个）" + (f"，缺：{missing}" if missing else ""))

    # ---- 2. Evaluation JSON: real baseline -----------------------------
    ev = json.loads((W4 / "results" / "evaluation.json").read_text(encoding="utf-8"))
    ok(ev.get("schema") == "feedback-agent.w4.evaluation.v1.0", "evaluation.json schema")
    b = ev["baseline"]
    rr = ev["rule_replay"]
    ok(b["n"] == rr["n"] == 120, "EVAL n=120（基线与规则回放同集）")
    metric(b, "problem_type", 120, 120, "基线")
    metric(b, "refund_risk", 109, 120, "基线")
    metric(b, "owner_team", 118, 120, "基线")
    metric(b, "group_id", 118, 120, "基线")
    metric(b, "exact_all_fields", 107, 120, "基线")
    base_bad = {
        "APP-021", "APP-027", "APP-028", "COM-005", "COM-015", "CS-001",
        "CS-002", "CS-004", "CS-011", "SAL-008", "SAL-015", "SAL-020", "SAL-025",
    }
    ok(b["mismatch_count"] == 13 and set(b["mismatch_uids"]) == base_bad, "基线 13 条错例 UID 正确")
    hb = b["high_risk"]
    ok((hb["tp"], hb["fp"], hb["fn"]) == (19, 1, 2), "基线高风险混淆：TP19 FP1 FN2")
    ok(set(hb["false_negatives"]) == {"CS-002", "SAL-008"} and hb["false_positives"] == ["APP-021"],
       "基线高风险漏判/误判 UID 正确")
    rev_b = b["review"]
    ok(rev_b["flagged"] == 25 and rev_b["unflagged"] == 95, "基线触发复核 25 / 自动确认 95")
    ok(rev_b["flagged_errors"] == 4 and rev_b["unflagged_errors"] == 9, "基线错例：复核区 4 / 自动确认区 9")
    ok(rev_b["auto_confirmed_accuracy"]["hit"] == 86 and rev_b["auto_confirmed_accuracy"]["n"] == 95,
       "基线自动确认区准确 86/95 = 90.53%")

    # ---- 3. Evaluation JSON: in-sample rule replay ---------------------
    ok(rr["version"] == "v1.1-rules.1", "规则回放版本 v1.1-rules.1")
    metric(rr, "problem_type", 120, 120, "规则回放")
    metric(rr, "refund_risk", 117, 120, "规则回放")
    metric(rr, "owner_team", 119, 120, "规则回放")
    metric(rr, "group_id", 119, 120, "规则回放")
    metric(rr, "exact_all_fields", 116, 120, "规则回放")
    ok(rr["mismatch_count"] == 4 and set(rr["mismatch_uids"]) == {"APP-021", "CS-004", "CS-011", "SAL-020"},
       "回放后仅余 4 条：APP-021 / CS-004 / CS-011 / SAL-020")
    fixed = {"APP-027", "APP-028", "COM-005", "COM-015", "CS-001", "CS-002", "SAL-008", "SAL-015", "SAL-025"}
    ok(rr["changed_count"] == 9 and set(rr["fixed_uids"]) == fixed, "规则回放改动恰好 9 条")
    hr = rr["high_risk"]
    ok((hr["tp"], hr["fp"], hr["fn"]) == (21, 1, 0), "回放后高风险：TP21 FP1 FN0（召回 100%，精确率 95.45%）")
    ok(hr["false_negatives"] == [] and hr["false_positives"] == ["APP-021"], "回放后仅 APP-021 为高估，无漏判")
    rules = rr["rules"]
    ok(len(rules) == 7 and sum(int(v["changed_count"]) for v in rules.values()) == 9,
       "7 条规则，共触发 9 条改动")
    ok(all(v["changed_count"] == len(v["changed_uids"]) for v in rules.values()), "每条规则计数与 UID 列表一致")
    rev_a = rr["review"]
    ok(rev_a["flagged"] == 32 and rev_a["unflagged"] == 88, "回放后触发复核 32 / 自动确认 88")
    ok(set(rev_a["errors_flagged"]) == {"APP-021", "SAL-020"}
       and set(rev_a["errors_unflagged"]) == {"CS-004", "CS-011"},
       "回放后错例：复核区 2 / 自动确认区 2")
    ok(rev_a["auto_confirmed_accuracy"]["hit"] == 86 and rev_a["auto_confirmed_accuracy"]["n"] == 88,
       "回放后自动确认区准确 86/88 = 97.73%")
    acc = ev["acceptance"]
    quality_keys = ["problem_type>=0.90", "high_risk_recall>=0.90", "owner_team>=0.85", "group_id>=0.85"]
    ok(all(acc["baseline"][k] is True for k in quality_keys), "基线 4 个质量阈值达标")
    ok(all(acc["rule_replay"][k] is True for k in quality_keys), "回放后 4 个质量阈值达标")
    ok(acc["timing"] == "not_measured_requires_real_human_experiment", "计时仍明确标记：未测")
    ok(acc["baseline"]["timing_saving>=40%"] is None and acc["rule_replay"]["timing_saving>=40%"] is None,
       "基线/回放均未填任何省时数字（timing_saving=None）")
    ok("same real Dify v1.0 outputs" in ev["provenance"]["retest_limit"],
       "provenance：v1.1 是同一批真实 Dify 输出的规则回放")
    ok(ev["db_state"]["feedback_count"] == 120, "evaluation db_state：feedback=120")

    # ---- 4. DEV-20 diagnostic + latency --------------------------------
    dev = ev["dev20"]
    d0 = dev["baseline"]
    d1 = dev["after_rule_replay"]
    ok(d0["n"] == d1["n"] == 20, "DEV n=20")
    metric(d0, "problem_type", 20, 20, "DEV 基线")
    metric(d0, "refund_risk", 19, 20, "DEV 基线")
    metric(d0, "owner_team", 20, 20, "DEV 基线")
    metric(d0, "group_id", 19, 20, "DEV 基线")
    metric(d0, "exact_all_fields", 19, 20, "DEV 基线")
    metric(d1, "refund_risk", 19, 20, "DEV 规则回放")
    ok(d0["mismatch_uids"] == d1["mismatch_uids"] == ["SAL-D04"],
       "DEV 基线/回放唯一错例 SAL-D04（规则未覆盖）")
    lat = dev["latency"]
    ok(lat["request_count"] == lat["successes"] == 20 and lat["failed"] == 0, "DEV 20/20 调用成功，0 失败")
    ok(lat["sum_request_latency_seconds"] > 0 and lat["wall_seconds"] > 0, "DEV 调用耗时已记录（仅接口计时）")

    # ---- 5. Production SQLite evidence (read only) --------------------
    db_path = W4 / ".." / "w3" / "runtime" / "feedback_ops_prod.sqlite3"
    db_path = db_path.resolve()
    if db_path.is_file():
        con = sqlite3.connect(str(db_path))
        try:
            cur = con.cursor()
            ok(cur.execute("SELECT COUNT(*) FROM feedback").fetchone()[0] == 120, "生产库 feedback=120")
            ok(cur.execute("SELECT COUNT(*) FROM feedback WHERE bitable_record_id IS NOT NULL AND trim(bitable_record_id)<>''").fetchone()[0] == 120,
               "生产库 120 行已绑定 bitable_record_id")
            rv = dict(cur.execute("SELECT review_status, COUNT(*) FROM feedback GROUP BY review_status").fetchall())
            ok(rv == {"已确认": 95, "待复核": 25}, f"生产库 review_status=已确认95/待复核25（实际 {rv}）")
            ps = dict(cur.execute("SELECT process_status, COUNT(*) FROM feedback GROUP BY process_status").fetchall())
            ok(ps == {"待处理": 120}, f"生产库 process_status=待处理120（实际 {ps}）")
            runs = dict(cur.execute("SELECT run_id, COUNT(*) FROM feedback GROUP BY run_id").fetchall())
            ok(sum(runs.values()) == 120 and len(runs) == 2,
               f"生产库行来自 2 个真实运行（最新109/早先11，不称同一 run_id）：{runs}")
            ok(cur.execute("SELECT COUNT(*) FROM exceptions WHERE status='open'").fetchone()[0] == 0, "生产库无 open 异常")
            rem_n, rem_slots = cur.execute(
                "SELECT COUNT(*), COUNT(DISTINCT slot_key) FROM reminders"
            ).fetchone()
            ok(
                rem_n == 1560 and rem_slots == 13,
                f"证据库 reminders={rem_n}（{rem_slots} 个提醒槽 × 120；含用户后续真实调度运行）",
            )
        finally:
            con.close()
    else:
        ok(False, f"未找到生产库：{db_path}")

    # ---- 6. Filled EVAL workbook (cached values after Excel recalc) ----
    wb_path = W4 / "results" / "W4_评测实测_v1.0.xlsx"
    wb = load_workbook(wb_path, data_only=True)
    expected_sheets = ["00_使用说明", "01_指标概览", "02_逐条对照_120", "03_badcase记录",
                       "04_计时记录", "05_校验用例", "06_分类别一致率", "07_v1.1复测"]
    ok(wb.sheetnames == expected_sheets, "W4 工作簿 8 个 sheet 顺序正确")
    s1 = wb["01_指标概览"]
    ok(s1["D5"].value == 120, "01 D5 已评估=120")
    ok(near(s1["D6"].value, 1.0), "01 D6 类型一致率=100%")
    ok(near(s1["D7"].value, 0.9047619047619048), "01 D7 风险一致率=90.48%")
    ok(near(s1["D8"].value, 0.95), "01 D8 高风险精确率=95%")
    ok(near(s1["D9"].value, 0.9833333333333333) and near(s1["D10"].value, 0.9833333333333333),
       "01 D9/D10 团队、归组=98.33%")
    ok(s1["D16"].value == 0 and s1["D17"].value == 0, "01 D16/D17 耗时=0（未计时）")
    ok(all(s1[c].value is None for c in ["D18", "D19", "D20", "D21"]),
       "01 D18–D21 省时/结论留空，不误报")
    s2 = wb["02_逐条对照_120"]
    ok(s2.max_row == 121 and s2.max_column == 18, "02 表 120 行×18 列")
    ok(all(s2.cell(r, c).value not in (None, "") for r in range(2, 122) for c in range(10, 14)),
       "02 J–M AI 四字段 120 行均已填")
    ok(all(s2.cell(r, 14).value == "是" for r in range(2, 122)), "02 类型命中 N 列 120 个“是”")
    cnt = lambda c: sum(1 for r in range(2, 122) if s2.cell(r, c).value == "是")
    ok((cnt(15), cnt(16), cnt(17)) == (109, 118, 118), "02 风险/团队/归组命中 109/118/118")
    ok(all(s2.cell(r, 18).value not in (None, "") for r in range(2, 122)), "02 复核备注 R 列 120 行已填")
    s3 = wb["03_badcase记录"]
    ok([s3.cell(r, 1).value for r in range(2, 15)] == [f"BC-{i:02d}" for i in range(1, 14)], "03 badcase BC-01..BC-13")
    vals = [s3.cell(r, 10).value for r in range(2, 15)]
    ok(vals.count("是") == 9 and vals.count("否") == 4, "03 修复确认：是9/否4")
    s4 = wb["04_计时记录"]
    ok(all(s4.cell(r, 4).value == "否" for r in range(2, 6)), "04 D2:D5 四轮均未完成=否")
    ok(all(s4.cell(r, c).value is None for r in range(2, 6) for c in (5, 6, 7)), "04 耗时/条数/均值仍留空")
    s5 = wb["05_校验用例"]
    ok([s5.cell(r, 1).value for r in range(2, 15)] == [f"TC-{i:02d}" for i in range(1, 14)], "05 校验用例 TC-01..TC-13")
    k5 = [s5.cell(r, 1).value for r in range(2, 15) if s5.cell(r, 7).value == "是"]
    ok(len(k5) == 12 and s5.cell(11, 7).value == "否", "05 通过12个；TC-10 仍为“否”（后端合并/拆分缺口）")
    s6 = wb["06_分类别一致率"]
    ok([s6.cell(r, 2).value for r in range(4, 11)] == [16, 12, 16, 17, 25, 11, 23],
       "06 分类别 gold 条数 16/12/16/17/25/11/23")
    ok(s6.cell(11, 2).value == 120 and s6.cell(11, 3).value == 120, "06 合计 gold=120、已评估=120")
    s7 = wb["07_v1.1复测"]
    ok(s7.max_row == 123 and s7.cell(3, 1).value == "feedback_uid", "07 v1.1 复测表 120 行、表头正确")
    changed = {s7.cell(r, 1).value for r in range(4, 124) if s7.cell(r, 12).value not in (None, "", "—")}
    ok(changed == fixed, "07 实际改动行与 evaluation.json fixed_uids 一致（9 条）")
    ok(all(s7.cell(r, 1).value not in (None, "") for r in range(4, 124)), "07 120 个 UID 均存在")
    ok(s7.cell(1, 1).value and ("同一批" in str(s7.cell(1, 1).value) or "同集" in str(s7.cell(1, 1).value)),
       "07 表标题注明：同一批真实 Dify v1.0 输出的本地回放")
    wb.close()

    # ---- 7. Timing workbooks remain blind and blank --------------------
    timing = W4 / "timing"
    manual = load_workbook(timing / "W4_计时实验_纯人工_120.xlsx", data_only=False)
    ok(manual.sheetnames == ["计时_纯人工", "作答口径"], "纯人工计时簿 sheet 名正确")
    ws = manual["计时_纯人工"]
    ok([ws.cell(3, c).value for c in range(1, 10)] ==
       ["序号", "feedback_uid", "渠道", "反馈原文", "问题类型", "退款风险", "责任团队", "组号", "备注（可选）"],
       "纯人工表头/列顺序正确")
    ok(all(ws.cell(r, c).value is None for r in range(4, 124) for c in range(5, 9)),
       "纯人工 A 卷 120×4 个作答字段全空")
    ok(not any("gold" in str(ws.cell(3, c).value).lower() for c in range(1, 10)), "纯人工表头无 gold 列")
    ok(len({ws.cell(r, 2).value for r in range(4, 124)}) == 120, "纯人工表 120 个 UID")
    manual.close()

    ai = load_workbook(timing / "W4_计时实验_AI辅助_120.xlsx", data_only=False)
    ok(ai.sheetnames == ["计时_AI辅助", "作答口径"], "AI 辅助计时簿 sheet 名正确")
    wa = ai["计时_AI辅助"]
    ok([wa.cell(3, c).value for c in range(1, 19)] ==
       ["序号", "feedback_uid", "渠道", "反馈原文", "AI问题类型", "AI退款风险", "AI责任团队", "AI组号",
        "AI组标题", "AI置信度", "AI证据摘录", "AI是否建议复核", "最终问题类型", "最终退款风险",
        "最终责任团队", "最终组号", "是否修改（自动）", "修改原因/备注"],
       "AI 辅助表头/列顺序正确")
    ok(all(wa.cell(r, c).value not in (None, "") for r in range(4, 124) for c in (13, 14, 15, 16)),
       "AI 辅助表 120 行默认最终值已预填（AI 建议，可改）")
    ok(all(isinstance(wa.cell(r, 17).value, str) and wa.cell(r, 17).value.startswith("=") for r in range(4, 124)),
       "AI 辅助表 Q 列 120 行自动比较公式存在")
    ok(all(wa.cell(r, 18).value is None for r in range(4, 124)), "AI 辅助表备注/修改原因 120 行为空（未实际作答）")
    ok(not any("gold" in str(wa.cell(3, c).value).lower() for c in range(1, 19)), "AI 辅助表头无 gold 列")
    ok(len({wa.cell(r, 2).value for r in range(4, 124)}) == 120, "AI 辅助表 120 个 UID")
    ai.close()

    # ---- 8. One-page PDF structure -------------------------------------
    pdf = (W4 / "W4_case_study_1page.pdf").read_bytes()
    ok(pdf.startswith(b"%PDF-") and len(pdf) > 100000, f"case study PDF 存在且非空（{len(pdf)} bytes）")
    ok(len(re.findall(rb"/Type\s*/Page(?!s)", pdf)) == 1 and re.search(rb"/Count\s+1\b", pdf) is not None,
       "case study PDF 结构：恰好 1 页")
    ok(re.search(rb"/MediaBox\s*\[\s*0\s+0\s+59\d(?:\.\d+)?\s+84\d(?:\.\d+)?\s*\]", pdf) is not None,
       "case study PDF 为 A4 页面尺寸")

    # ---- 9. README statements and links -------------------------------
    root_md = (ROOT / "README.md").read_text(encoding="utf-8")
    ok("计时实验" in root_md and "未执行" in root_md, "根 README 保留未执行计时实验的边界")
    ok("不是新模型" in root_md and "不是新 prompt" in root_md and "不是泛化" in root_md,
       "根 README 保留 v1.1 同集回放边界")
    ok("42.1%" in root_md and ("不能宣称" in root_md or "不得" in root_md),
       "根 README 保留省时结果禁用口径")
    ok("后续状态（2026-12-19）" in (ROOT / "w2" / "README.md").read_text(encoding="utf-8")
       and "后续状态（2026-12-19）" in (ROOT / "w3" / "README.md").read_text(encoding="utf-8"),
       "W2/W3 README 已加后续状态说明（不再误称未联机）")
    link_files = [ROOT / "README.md", ROOT / "w2" / "README.md", ROOT / "w3" / "README.md", *sorted(W4.rglob("*.md"))]
    n_links = 0
    broken = []
    for md in link_files:
        text = md.read_text(encoding="utf-8")
        for m in re.finditer(r"\]\(([^)]+)\)", text):
            target = m.group(1).strip()
            if target.startswith(("http://", "https://", "mailto:", "#")):
                continue
            part = target.split("#")[0].strip("<>")
            if not part:
                continue
            n_links += 1
            if not (md.parent / part).resolve().exists():
                broken.append(f"{md.relative_to(ROOT)} → {target}")
    ok(n_links >= 31 and not broken, f"README/报告相对链接可解析（{n_links} 个）" + (f"；broken={broken}" if broken else ""))

    print(f"\n{'=' * 60}")
    if FAILURES:
        print(f"W4 FINAL VERIFICATION FAILED: {len(FAILURES)} failed / {PASS} passed")
        for item in FAILURES:
            print("  -", item)
        return 1
    print(f"W4 FINAL VERIFICATION PASSED: {PASS} checks")
    return 0


if __name__ == "__main__":
    sys.exit(main())
