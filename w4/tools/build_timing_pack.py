#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Build the blind, ready-to-use W4 timing-experiment workbooks (no timings filled).

The output workbooks intentionally contain NO gold labels:
  w4/timing/W4_计时实验_纯人工_120.xlsx
  w4/timing/W4_计时实验_AI辅助_120.xlsx

The manual condition shows only feedback.  The AI-assisted condition shows
the REAL v1.0 Dify outputs from the production SQLite (read-only), with the
final columns pre-filled from those suggestions.  Both contain the same
taxonomy reference.  A human must actually perform the experiment; this
script only prepares the materials and never invents timing values.
"""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))
import w1_data  # noqa: E402

DB_PATH = ROOT / "w3" / "runtime" / "feedback_ops_prod.sqlite3"
OUT_DIR = ROOT / "w4" / "timing"
MANUAL_OUT = OUT_DIR / "W4_计时实验_纯人工_120.xlsx"
AI_OUT = OUT_DIR / "W4_计时实验_AI辅助_120.xlsx"

NAVY = "172033"
SLATE = "64748B"
LIGHT = "F8FAFC"
BLUE_BG = "EAF2FF"
YELLOW_BG = "FFF7D6"
GREEN_BG = "ECFDF5"
WARN_BG = "FEF2F2"
WHITE = "FFFFFF"
THIN = Side(style="thin", color="D9E2EC")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)

TYPE_NAMES = [row[1] for row in w1_data.TYPES]
RISK_NAMES = ["高", "中", "低"]
OWNER_NAMES = ["产品", "运营", "客服", "销售", "待确认"]
GROUP_IDS = [row[0] for row in w1_data.GROUPS]
GROUP_TITLES = {row[0]: row[1] for row in w1_data.GROUPS}


def list_formula(values: list[str]) -> str:
    return '"' + ",".join(values) + '"'


def paint(cell, color: str) -> None:
    cell.fill = PatternFill("solid", fgColor=color)


def style_header(ws, row: int, ncols: int) -> None:
    for c in range(1, ncols + 1):
        cell = ws.cell(row=row, column=c)
        cell.font = Font(bold=True, color=WHITE, size=10)
        cell.fill = PatternFill("solid", fgColor=NAVY)
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = BORDER
    ws.row_dimensions[row].height = 34


def title_rows(ws, ncols: int, title: str, note: str) -> None:
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=ncols)
    c = ws.cell(1, 1, title)
    c.font = Font(bold=True, size=15, color=WHITE)
    c.fill = PatternFill("solid", fgColor=NAVY)
    c.alignment = Alignment(vertical="center")
    ws.row_dimensions[1].height = 36
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=ncols)
    c = ws.cell(2, 1, note)
    c.font = Font(size=10, color="475569")
    c.fill = PatternFill("solid", fgColor=LIGHT)
    c.alignment = Alignment(vertical="center", wrap_text=True)
    ws.row_dimensions[2].height = 40


def widths(ws, values: dict[int, float]) -> None:
    for col, width in values.items():
        ws.column_dimensions[get_column_letter(col)].width = width


def add_dv(ws: ws_type, formula: str, cell_range: str) -> None:
    dv = DataValidation(type="list", formula1=formula, allow_blank=True)
    ws.add_data_validation(dv)
    dv.add(cell_range)


def reference_sheet(wb: Workbook) -> None:
    ws = wb.create_sheet("作答口径")
    ws["A1"] = "作答口径（两种条件使用同一份）"
    ws["A1"].font = Font(bold=True, size=15, color=NAVY)
    ws["A2"] = "正式口径以 03_分类体系与字段字典.md 为准；本表是便于作答的速查，不含任何逐条答案。"
    ws["A2"].font = Font(size=10, color=SLATE)
    r = 4
    ws.cell(r, 1, "问题类型").font = Font(bold=True, size=11)
    r += 1
    for code, name, definition, *_ in w1_data.TYPES:
        ws.cell(r, 1, code).font = Font(bold=True, color=SLATE)
        ws.cell(r, 2, name).font = Font(bold=True)
        ws.cell(r, 3, definition)
        r += 1
    r += 1
    ws.cell(r, 1, "退款风险").font = Font(bold=True, size=11)
    r += 1
    for level, rule, *_ in w1_data.RISKS:
        ws.cell(r, 1, level).font = Font(bold=True)
        ws.cell(r, 2, rule)
        r += 1
    r += 1
    ws.cell(r, 1, "责任团队路由（按顺序先命中先得）").font = Font(bold=True, size=11)
    r += 1
    for i, (owner, rule, _example) in enumerate(w1_data.OWNER_RULES, 1):
        ws.cell(r, 1, f"{i}. {owner}").font = Font(bold=True)
        ws.cell(r, 2, rule)
        r += 1
    r += 1
    ws.cell(r, 1, "问题组字典（组号 / 标题 / 主类型 / 主责团队）").font = Font(bold=True, size=11)
    r += 1
    for gid, title, typ, owner, desc in w1_data.GROUPS:
        ws.cell(r, 1, gid).font = Font(bold=True, color=SLATE)
        ws.cell(r, 2, title).font = Font(bold=True)
        ws.cell(r, 3, typ)
        ws.cell(r, 4, owner)
        ws.cell(r, 5, desc)
        r += 1
    widths(ws, {1: 13, 2: 28, 3: 36, 4: 14, 5: 66})
    for row in ws.iter_rows(min_row=1, max_row=r - 1, max_col=5):
        for cell in row:
            cell.alignment = Alignment(vertical="top", wrap_text=True)
    ws.freeze_panes = "A4"
    ws.sheet_view.showGridLines = False


def load_prod_rows() -> dict[str, sqlite3.Row]:
    if not DB_PATH.exists():
        raise FileNotFoundError(DB_PATH)
    uri = "file:" + DB_PATH.as_posix() + "?mode=ro"
    con = sqlite3.connect(uri, uri=True)
    con.row_factory = sqlite3.Row
    try:
        rows = {r["feedback_uid"]: r for r in con.execute("SELECT * FROM feedback WHERE feedback_uid LIKE '%-%'")}
    finally:
        con.close()
    # Only EVAL rows (APP-001..030 etc.), never DEV. The w1_data.EVAL order is the order in the pack.
    return rows


def build_manual() -> Path:
    wb = Workbook()
    ws = wb.active
    ws.title = "计时_纯人工"
    ncols = 9
    title_rows(
        ws,
        ncols,
        "W4 计时实验 · 纯人工条件（R-01）｜逐条作答",
        "记录开始/结束时间后再开始。只依据原文与同一份口径，逐条填 4 个字段（问题类型/退款风险/责任团队/组号）。本表不含 gold，也不要打开 AI 辅助版或任何评测结果。",
    )
    header = ["序号", "feedback_uid", "渠道", "反馈原文", "问题类型", "退款风险", "责任团队", "组号", "备注（可选）"]
    ws.append([])
    for i, h in enumerate(header, 1):
        ws.cell(3, i, h)
    style_header(ws, 3, ncols)
    for idx, entry in enumerate(w1_data.EVAL, 1):
        r = idx + 3
        ws.cell(r, 1, idx)
        ws.cell(r, 2, entry["uid"])
        # The channel is from the frozen workbook but derivable from UID; keep the exact label here.
        channel = w1_data.CHANNELS[entry["uid"].split("-")[0]]
        ws.cell(r, 3, channel)
        ws.cell(r, 4, entry["text"])
        for c in range(1, ncols + 1):
            cell = ws.cell(r, c)
            cell.border = BORDER
            cell.alignment = Alignment(vertical="top", wrap_text=(c in (3, 4, 9)))
            cell.font = Font(size=10)
            if c in (5, 6, 7, 8):
                paint(cell, YELLOW_BG)
                cell.alignment = Alignment(horizontal="center", vertical="center")
            elif c == 1:
                cell.alignment = Alignment(horizontal="center", vertical="top")
        ws.row_dimensions[r].height = 30
    add_dv(ws, list_formula(TYPE_NAMES), "E4:E123")
    add_dv(ws, list_formula(RISK_NAMES), "F4:F123")
    add_dv(ws, list_formula(OWNER_NAMES), "G4:G123")
    add_dv(ws, list_formula(GROUP_IDS), "H4:H123")
    widths(ws, {1: 6, 2: 13, 3: 15, 4: 64, 5: 17, 6: 10, 7: 12, 8: 9, 9: 26})
    ws.freeze_panes = "A4"
    ws.auto_filter.ref = "A3:I123"
    ws.sheet_view.showGridLines = False
    reference_sheet(wb)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    wb.save(MANUAL_OUT)
    return MANUAL_OUT


def build_ai_assisted(prod: dict[str, sqlite3.Row]) -> Path:
    wb = Workbook()
    ws = wb.active
    ws.title = "计时_AI辅助"
    ncols = 18
    title_rows(
        ws,
        ncols,
        "W4 计时实验 · AI+人工条件（R-02）｜AI 建议已显示",
        "AI 建议来自真实 Dify v1.0 运行。逐条读原文并复核：接受→保留最终列；修改→覆盖最终列并填原因。最终列默认=AI 值；Q 列自动判是否修改。请勿查看 gold。AI 等待时间须另计并写进 04 记录。",
    )
    header = [
        "序号", "feedback_uid", "渠道", "反馈原文",
        "AI问题类型", "AI退款风险", "AI责任团队", "AI组号", "AI组标题", "AI置信度", "AI证据摘录", "AI是否建议复核",
        "最终问题类型", "最终退款风险", "最终责任团队", "最终组号", "是否修改（自动）", "修改原因/备注",
    ]
    # Header is row 3; row 2 is the merged note, so remove row 3 above and write at row 3 directly.
    for i, h in enumerate(header, 1):
        ws.cell(3, i, h)
    style_header(ws, 3, ncols)
    for idx, entry in enumerate(w1_data.EVAL, 1):
        uid = entry["uid"]
        row = prod.get(uid)
        if row is None:
            raise RuntimeError(f"missing real Dify baseline row for {uid}; build timing pack only after real prod data exists")
        r = idx + 3
        values = [
            idx, uid, row["channel"], row["raw_text"],
            row["ai_problem_type"], row["ai_refund_risk"], row["ai_owner_team"], row["ai_group_id"],
            GROUP_TITLES.get(row["ai_group_id"], ""), row["ai_confidence"], row["ai_evidence_quote"],
            "是" if bool(row["ai_needs_human_review"]) else "否",
            row["ai_problem_type"], row["ai_refund_risk"], row["ai_owner_team"], row["ai_group_id"],
            f'=IF(COUNTA(M{r}:P{r})<4,"",IF(AND(M{r}=E{r},N{r}=F{r},O{r}=G{r},P{r}=H{r}),"否","是"))',
            "",
        ]
        for c, value in enumerate(values, 1):
            ws.cell(r, c, value)
        for c in range(1, ncols + 1):
            cell = ws.cell(r, c)
            cell.border = BORDER
            cell.font = Font(size=10)
            cell.alignment = Alignment(vertical="top", wrap_text=(c in (3, 4, 11, 18)))
            if 5 <= c <= 12:
                paint(cell, BLUE_BG)
            if 13 <= c <= 16:
                paint(cell, YELLOW_BG)
            if c == 17:
                paint(cell, GREEN_BG)
            if c in (1, 6, 8, 10, 12, 14, 16, 17):
                cell.alignment = Alignment(horizontal="center", vertical="center")
        ws.row_dimensions[r].height = 32
    add_dv(ws, list_formula(TYPE_NAMES), "M4:M123")
    add_dv(ws, list_formula(RISK_NAMES), "N4:N123")
    add_dv(ws, list_formula(OWNER_NAMES), "O4:O123")
    add_dv(ws, list_formula(GROUP_IDS), "P4:P123")
    widths(ws, {1: 6, 2: 13, 3: 15, 4: 50, 5: 16, 6: 10, 7: 12, 8: 9, 9: 27, 10: 10, 11: 42, 12: 12, 13: 16, 14: 10, 15: 12, 16: 9, 17: 15, 18: 28})
    ws.freeze_panes = "E4"
    ws.auto_filter.ref = "A3:R123"
    ws.sheet_view.showGridLines = False
    reference_sheet(wb)
    wb.save(AI_OUT)
    return AI_OUT


def main() -> int:
    prod = load_prod_rows()
    if len(prod) != 120:
        raise RuntimeError(f"expected 120 real prod feedback rows, got {len(prod)}")
    manual = build_manual()
    ai = build_ai_assisted(prod)
    print("wrote", manual)
    print("wrote", ai)
    print("NOTE: blank timing workbooks only; NO timing is filled or fabricated here.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
