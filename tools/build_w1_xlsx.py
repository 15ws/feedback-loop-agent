# -*- coding: utf-8 -*-
"""生成 W1 的两份 xlsx：模拟反馈数据集与评测记录模板。"""
import os
from collections import Counter
from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.formatting.rule import CellIsRule

from w1_data import (
    EVAL, DEV, GROUPS, GROUP_BY_ID, TYPES, RISKS, OWNER_ROUTE, CHANNELS, stats,
)

OUT = str(Path(__file__).resolve().parents[1])
FONT = "Microsoft YaHei"
DARK = "1F3864"
HEAD = "2F5597"
SECTION = "D9E2F3"
INPUT = "FFF2CC"
FORMULA = "E2EFDA"
EDGE = "FCE4D6"
GRAY = "F2F2F2"
THIN = Side(style="thin", color="BFBFBF")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)

ALL_GROUPS = [g[0] for g in GROUPS]


def box(ws, r1, c1, r2, c2, value=None, *, bold=False, size=10,
        color="000000", bg=None, h="left", v="center", wrap=True, border=True):
    if (r1, c1) != (r2, c2):
        ws.merge_cells(start_row=r1, start_column=c1, end_row=r2, end_column=c2)
    for r in range(r1, r2 + 1):
        for c in range(c1, c2 + 1):
            cell = ws.cell(row=r, column=c)
            if border:
                cell.border = BORDER
            if bg:
                cell.fill = PatternFill("solid", fgColor=bg)
    cell = ws.cell(row=r1, column=c1)
    if value is not None:
        cell.value = value
    cell.font = Font(name=FONT, bold=bold, size=size, color=color)
    cell.alignment = Alignment(horizontal=h, vertical=v, wrap_text=wrap)
    return cell


def grid(ws, r1, r2, c1, c2, *, bold=False, size=10, color="000000",
         bg=None, h="left", v="center", wrap=True):
    for r in range(r1, r2 + 1):
        for c in range(c1, c2 + 1):
            cell = ws.cell(row=r, column=c)
            cell.font = Font(name=FONT, bold=bold, size=size, color=color)
            cell.alignment = Alignment(horizontal=h, vertical=v, wrap_text=wrap)
            cell.border = BORDER
            if bg:
                cell.fill = PatternFill("solid", fgColor=bg)


def widths(ws, ws_widths):
    for i, w in enumerate(ws_widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w


def section_row(ws, row, ncols, text):
    box(ws, row, 1, row, ncols, text, bold=True, size=11, color=DARK, bg=SECTION, wrap=False)


def title_row(ws, row, ncols, text, size=14):
    box(ws, row, 1, row, ncols, text, bold=True, size=size, color="FFFFFF", bg=DARK, h="left", wrap=False)


def note_row(ws, row, ncols, text, *, color="666666", size=9, bg=None, bold=False, h="left"):
    box(ws, row, 1, row, ncols, text, color=color, size=size, bg=bg, bold=bold, h=h, wrap=True)


def ts_for(uid):
    from datetime import datetime, timedelta
    parts = uid.split("-")
    ch = parts[0]
    is_dev = parts[1].startswith("D")
    idx = int(parts[1][1:]) if is_dev else int(parts[1])
    off_min = {"APP": 0, "CS": 7, "COM": 13, "SAL": 22}[ch]
    if is_dev:
        base = datetime(2026, 10, 12, 9, 0) + timedelta(
            days=idx - 1, hours=((idx * 3) % 9) + 1, minutes=((idx * 13) % 60) + off_min)
    else:
        base = datetime(2026, 11, 1, 8, 0) + timedelta(
            days=idx - 1, hours=((idx * 3) % 10) + 1, minutes=((idx * 11) % 60) + off_min)
    return base


def add_sheet_title(ws, text, sub=None):
    title_row(ws, 1, ws.max_column or 1, text)
    if sub:
        note_row(ws, 2, ws.max_column or 1, sub)


# ---------------------------------------------------------------------------
# 05_模拟反馈数据集_v1.0.xlsx
# ---------------------------------------------------------------------------
def build_dataset():
    s = stats()
    wb = Workbook()
    wb.properties.creator = "反馈闭环 Agent 项目"
    wb.properties.title = "模拟反馈数据集 v1.0"
    wb.properties.description = "多渠道反馈洞察与任务协同 AI Agent · W1 数据集（全部虚构）"

    # ---------------- 说明 ----------------
    ws = wb.active
    ws.title = "说明"
    widths(ws, [20, 30, 10, 4, 13, 8, 8, 4, 12, 8, 8])
    ws.sheet_view.showGridLines = False
    ws.sheet_view.zoomScale = 95

    box(ws, 1, 1, 1, 11, "模拟反馈数据集 v1.0 ｜ 多渠道反馈洞察与任务协同 AI Agent",
        bold=True, size=15, color="FFFFFF", bg=DARK, wrap=False)
    note_row(ws, 2, 11, "版本 v1.0 · 生成日期 2026-12-18 · 全部为虚构模拟数据，不含真实用户信息", color="595959")

    section_row(ws, 4, 11, "文件里有什么")
    box(ws, 5, 1, 5, 1, "工作表", bold=True, color="FFFFFF", bg=HEAD, h="center")
    box(ws, 5, 2, 5, 8, "内容", bold=True, color="FFFFFF", bg=HEAD, h="center")
    box(ws, 5, 9, 5, 11, "条数", bold=True, color="FFFFFF", bg=HEAD, h="center")
    rows = [
        ("评测集_120", "评测用 gold label：四类标签 + 问题组 + 边界样本标记；120 条 = 4 渠道 × 30 条", "120"),
        ("开发集_20", "只用于调 prompt / 试跑，不计入 120 条成绩（每渠道 5 条）", "20"),
        ("问题组字典", "31 个问题组：组标题、类型、主责、判定要点、示例 ID", "31"),
        ("分类体系", "7 类问题类型 + 3 档退款风险 + 5 个责任团队 + 路由规则", "—"),
        ("字段说明", "11 个字段的定义、必填与示例", "11"),
    ]
    for i, (a, b, c) in enumerate(rows, 6):
        box(ws, i, 1, i, 1, a, bold=True, wrap=False)
        box(ws, i, 2, i, 8, b)
        box(ws, i, 9, i, 11, c, h="center")

    section_row(ws, 12, 11, "评测集标签分布（自动统计，不使用 AI 输出）")
    # 类型 block
    box(ws, 13, 1, 13, 1, "问题类型", bold=True, color="FFFFFF", bg=HEAD, h="center")
    box(ws, 13, 2, 13, 2, "条数", bold=True, color="FFFFFF", bg=HEAD, h="center")
    box(ws, 13, 3, 13, 3, "占比", bold=True, color="FFFFFF", bg=HEAD, h="center")
    for i, t in enumerate(TYPES, 14):
        name = t[1]
        box(ws, i, 1, i, 1, t[0] + " " + name, wrap=False)
        box(ws, i, 2, i, 2, s["types"][name], h="center")
        c = box(ws, i, 3, i, 3, s["types"][name] / s["total"], h="center")
        c.number_format = "0.0%"
    box(ws, 21, 1, 21, 1, "合计", bold=True)
    box(ws, 21, 2, 21, 2, s["total"], bold=True, h="center")
    box(ws, 21, 3, 21, 3, 1.0, bold=True, h="center").number_format = "0.0%"
    # 风险 block
    box(ws, 13, 5, 13, 5, "退款风险", bold=True, color="FFFFFF", bg=HEAD, h="center")
    box(ws, 13, 6, 13, 6, "条数", bold=True, color="FFFFFF", bg=HEAD, h="center")
    box(ws, 13, 7, 13, 7, "占比", bold=True, color="FFFFFF", bg=HEAD, h="center")
    for i, r in enumerate(["高", "中", "低"], 14):
        box(ws, i, 5, i, 5, r, h="center")
        box(ws, i, 6, i, 6, s["risks"].get(r, 0), h="center")
        box(ws, i, 7, i, 7, s["risks"].get(r, 0) / s["total"], h="center").number_format = "0.0%"
    box(ws, 17, 5, 17, 5, "合计", bold=True)
    box(ws, 17, 6, 17, 6, s["total"], bold=True, h="center")
    box(ws, 17, 7, 17, 7, 1.0, bold=True, h="center").number_format = "0.0%"
    # 责任团队 block
    box(ws, 13, 9, 13, 9, "责任团队", bold=True, color="FFFFFF", bg=HEAD, h="center")
    box(ws, 13, 10, 13, 10, "条数", bold=True, color="FFFFFF", bg=HEAD, h="center")
    box(ws, 13, 11, 13, 11, "占比", bold=True, color="FFFFFF", bg=HEAD, h="center")
    for i, o in enumerate(["产品", "运营", "客服", "销售", "待确认"], 14):
        box(ws, i, 9, i, 9, o, h="center")
        box(ws, i, 10, i, 10, s["owners"].get(o, 0), h="center")
        box(ws, i, 11, i, 11, s["owners"].get(o, 0) / s["total"], h="center").number_format = "0.0%"
    box(ws, 19, 9, 19, 9, "合计", bold=True)
    box(ws, 19, 10, 19, 10, s["total"], bold=True, h="center")
    box(ws, 19, 11, 19, 11, 1.0, bold=True, h="center").number_format = "0.0%"
    box(ws, 22, 1, 22, 11, "边界样本 is_edge_case=是：{} 条（{:.1f}%）；开发集 {} 条；问题组 {} 个。".format(
        s["edges"], s["edges"] / s["total"] * 100, s["dev"], len(GROUPS)),
        color="595959", size=9)

    section_row(ws, 24, 11, "怎么用")
    tips = [
        "1. 先读《03_分类体系与字段字典》和《04_标注手册》，再使用本数据；评测模板见《06_评测记录模板_v1.0.xlsx》。",
        "2. gold 字段（problem_type / refund_risk / owner_team / group_id / group_title）已冻结，评测期间不要改。",
        "3. 评测时把 AI 输出填进评测模板的《02_逐条对照_120》，不要在本工作簿里覆盖 gold。",
        "4. 《开发集_20》只用于调 prompt / 试跑，不计入 120 条成绩，避免“拿考题复习”。",
        "5. is_edge_case=是 的 {} 条存在判定取舍，label_note 写了依据；建议单独看边界样本一致率。".format(s["edges"]),
        "6. 全部为虚构模拟数据：日期、客户名、金额、手机号等均为造数。",
        "7. 新增样本时保持 feedback_uid 唯一；出现新问题组先在《问题组字典》登记新 group_id。",
        "8. 本文件由 tools/build_w1_xlsx.py 生成（数据源 tools/w1_data.py）；改数据请改数据源后重跑。",
    ]
    for i, t in enumerate(tips, 25):
        box(ws, i, 1, i, 11, t, wrap=False, h="left")
        ws.row_dimensions[i].height = 22
    ws.freeze_panes = "A1"

    # ---------------- 数据 sheet ----------------
    def write_data_sheet(sheet_name, rows, tab_color):
        w = wb.create_sheet(sheet_name)
        w.sheet_properties.tabColor = tab_color
        headers = ["feedback_uid\n编号", "channel\n渠道", "collected_at\n采集时间", "raw_text\n原始反馈",
                   "problem_type\n问题类型", "refund_risk\n退款风险", "owner_team\n责任团队",
                   "group_id\n组号", "group_title\n组标题", "is_edge_case\n边界样本", "label_note\n标注说明"]
        ws_widths = [11, 15, 16, 58, 13, 9, 10, 7, 24, 8, 44]
        widths(w, ws_widths)
        w.sheet_view.zoomScale = 90
        for c, h in enumerate(headers, 1):
            cell = w.cell(row=1, column=c, value=h)
        grid(w, 1, 1, 1, len(headers), bg=HEAD, color="FFFFFF", bold=True, h="center")
        w.row_dimensions[1].height = 34
        for i, item in enumerate(rows, 2):
            g = GROUP_BY_ID[item["gid"]]
            vals = [item["uid"], CHANNELS[item["uid"].split("-")[0]], ts_for(item["uid"]), item["text"],
                    item["typ"], item["risk"], item["owner"], item["gid"], g[1], item["edge"], item["note"]]
            for c, v in enumerate(vals, 1):
                cell = w.cell(row=i, column=c, value=v)
                if c == 3:
                    cell.number_format = "yyyy-mm-dd hh:mm"
            grid(w, i, i, 1, len(headers), wrap=True, size=10)
            w.cell(row=i, column=1).font = Font(name=FONT, size=10, bold=True)
            w.cell(row=i, column=3).number_format = "yyyy-mm-dd hh:mm"
            w.cell(row=i, column=4).alignment = Alignment(wrap_text=True, vertical="center")
            if item["edge"] == "是":
                w.cell(row=i, column=10).fill = PatternFill("solid", fgColor=EDGE)
            w.row_dimensions[i].height = 30
        w.freeze_panes = "D2"
        w.auto_filter.ref = "A1:K{}".format(len(rows) + 1)
        dv_edge = DataValidation(type="list", formula1='"是,否"', allow_blank=False)
        dv_edge.error = "只能填 是 / 否"
        dv_edge.errorTitle = "取值不合法"
        w.add_data_validation(dv_edge)
        dv_edge.add("J2:J{}".format(len(rows) + 1))
        return w

    write_data_sheet("评测集_120", EVAL, "2F5597")
    write_data_sheet("开发集_20", DEV, "8EA9DB")

    # ---------------- 问题组字典 ----------------
    w = wb.create_sheet("问题组字典")
    w.sheet_properties.tabColor = "70AD47"
    widths(w, [9, 30, 16, 12, 46, 10, 10, 28, 20])
    w.sheet_view.showGridLines = False
    title_row(w, 1, 9, "问题组字典 ｜ 归组标准 v1.0（G01–G31）")
    note_row(w, 2, 9, "归组看“问题得一样”而不是“类型相同”：同类型可以拆多个组，同一组可以跨渠道。新组先登记再使用。", color="595959")
    headers = ["组号", "组标题", "主要问题类型", "主责团队", "判定要点 / 包含的症状", "评测条数", "开发条数", "评测示例", "开发示例"]
    for c, h in enumerate(headers, 1):
        w.cell(row=4, column=c, value=h)
    grid(w, 4, 4, 1, 9, bg=HEAD, color="FFFFFF", bold=True, h="center")
    w.row_dimensions[4].height = 30
    for i, g in enumerate(GROUPS, 5):
        gid, name, typ, owner, desc = g
        ev_ids = [x["uid"] for x in EVAL if x["gid"] == gid]
        dv_ids = [x["uid"] for x in DEV if x["gid"] == gid]
        vals = [gid, name, typ, owner, desc, len(ev_ids), len(dv_ids),
                "、".join(ev_ids[:3]), "、".join(dv_ids[:3])]
        for c, v in enumerate(vals, 1):
            w.cell(row=i, column=c, value=v)
        grid(w, i, i, 1, 9, size=10)
        w.cell(row=i, column=1).font = Font(name=FONT, size=10, bold=True)
        w.row_dimensions[i].height = 26
    w.freeze_panes = "A5"
    w.auto_filter.ref = "A4:I{}".format(len(GROUPS) + 4)

    # ---------------- 分类体系 ----------------
    w = wb.create_sheet("分类体系")
    w.sheet_properties.tabColor = "BF8F00"
    widths(w, [10, 22, 46, 40, 38, 22])
    w.sheet_view.showGridLines = False
    title_row(w, 1, 6, "分类体系与判定规则 v1.0")
    note_row(w, 2, 6, "本页是《03_分类体系与字段字典.md》的速查版；gold label 全部按此口径标注。", color="595959")
    section_row(w, 4, 6, "1) 问题类型 problem_type（7 类，单选）")
    for c, h in enumerate(["编码", "类型", "定义（一句话）", "典型正例", "容易混 / 不算", "常见主责团队"], 1):
        w.cell(row=5, column=c, value=h)
    grid(w, 5, 5, 1, 6, bg=HEAD, color="FFFFFF", bold=True, h="center")
    for i, row in enumerate(TYPES, 6):
        for c, v in enumerate(row, 1):
            w.cell(row=i, column=c, value=v)
        grid(w, i, i, 1, 6, size=10)
        w.cell(row=i, column=1).font = Font(name=FONT, size=10, bold=True)
        w.row_dimensions[i].height = 42

    section_row(w, 14, 6, "2) 退款风险 refund_risk（3 档）")
    for c, h in enumerate(["等级", "定义", "判定信号 / 示例", "判定顺序"], 1):
        w.cell(row=15, column=c, value=h)
    grid(w, 15, 15, 1, 4, bg=HEAD, color="FFFFFF", bold=True, h="center")
    for i, row in enumerate(RISKS, 16):
        for c, v in enumerate(row, 1):
            w.cell(row=i, column=c, value=v)
        grid(w, i, i, 1, 4, size=10)
        w.row_dimensions[i].height = 36
    box(w, 19, 1, 19, 6, "注意：先看资金损失与明确退款诉求，再看金额/质量争议，否则判低；不要用语气强弱判断。退款风险 ≠ 问题类型。",
        color="B45309", size=10, bg=INPUT)

    section_row(w, 21, 6, "3) 责任团队 owner_team（单选，按顺序匹配，先命中先得）")
    for c, h in enumerate(["顺序", "条件", "责任团队"], 1):
        w.cell(row=22, column=c, value=h)
    grid(w, 22, 22, 1, 3, bg=HEAD, color="FFFFFF", bold=True, h="center")
    for i, (order, cond, owner) in enumerate(OWNER_ROUTE, 23):
        w.cell(row=i, column=1, value=order)
        w.cell(row=i, column=2, value=cond)
        w.cell(row=i, column=3, value=owner)
        grid(w, i, i, 1, 3, size=10)
        w.merge_cells(start_row=i, start_column=2, end_row=i, end_column=4)
        w.cell(row=i, column=4).border = BORDER
        w.row_dimensions[i].height = 32
    box(w, 29, 1, 29, 6, "提示：渠道 ≠ 责任团队。销售转述的功能 bug 是产品；客服渠道里的活动规则咨询是运营；信息严重不足→待确认。",
        color="595959", size=9)

    section_row(w, 31, 6, "4) 问题类型判定顺序（一条反馈有多个主题时）")
    rules = [
        "0) 先找问题本身，不是用户想要的补偿。例：“少发一箱奶，要求退款”→ 类型 物流与交付，退款诉求记入 refund_risk=高。",
        "1) 如果反馈只谈资金/交易流程本身（说不清商品/服务原因）→ 支付与退款。",
        "2) 多问题主题时按优先级取第一个：支付与退款 ＞ 账号与权限 ＞ 物流与交付 ＞ 功能缺陷 ＞ 性能与稳定性 ＞ 服务体验 ＞ 咨询与建议；其余问题写进 label_note。",
        "3) 询问规则/怎么操作、没有说“坏了/不能用/错了”→ 咨询与建议。",
        "4) 功能建议 → 咨询与建议；若明确要求修复某个功能 → 按功能缺陷等对应类型。",
        "5) 歧义先按优先级选主类并在 label_note 写依据；信息严重不足时 owner_team 填“待确认”，不硬猜。",
    ]
    for i, t in enumerate(rules, 32):
        box(w, i, 1, i, 6, t, size=10)
        w.row_dimensions[i].height = 26 if i != 34 else 40
    w.freeze_panes = "A1"

    # ---------------- 字段说明 ----------------
    w = wb.create_sheet("字段说明")
    w.sheet_properties.tabColor = "7F7F7F"
    widths(w, [18, 18, 28, 10, 66])
    w.sheet_view.showGridLines = False
    title_row(w, 1, 5, "字段说明 ｜ gold label 表（评测集_120 / 开发集_20）")
    note_row(w, 2, 5, "AI 输出与人工修正字段（ai_* / final_* / reviewer 等）见《03_分类体系与字段字典.md》第 5 节。", color="595959")
    heads = ["字段", "中文", "类型", "必填", "说明 / 示例"]
    for c, h in enumerate(heads, 1):
        w.cell(row=4, column=c, value=h)
    grid(w, 4, 4, 1, 5, bg=HEAD, color="FFFFFF", bold=True, h="center")
    flds = [
        ("feedback_uid", "反馈唯一键", "文本", "是", "形如 APP-001 / CS-D01；前缀=渠道，唯一不重复；重复写入的幂等依据"),
        ("channel", "渠道", "文本", "是", "应用商店评论 / 客服工单 / 社群问卷 / 销售/客户成功"),
        ("collected_at", "采集时间", "日期时间", "是", "ISO 时间（本表显示为 yyyy-mm-dd hh:mm）"),
        ("raw_text", "原始反馈", "长文本", "是", "原文，不改写、不总结；模拟数据无真实个人信息"),
        ("problem_type", "问题类型", "枚举（7选1）", "是", "功能缺陷 / 性能与稳定性 / 支付与退款 / 账号与权限 / 物流与交付 / 服务体验 / 咨询与建议"),
        ("refund_risk", "退款风险", "枚举", "是", "高 / 中 / 低（定义与边界见分类体系）"),
        ("owner_team", "责任团队", "枚举", "是", "产品 / 运营 / 客服 / 销售 / 待确认"),
        ("group_id", "问题组编号", "文本", "是", "G01–G31；必须存在于《问题组字典》"),
        ("group_title", "问题组标题", "文本", "是", "由 group_id 带出的组标题；不由模型自由改写"),
        ("is_edge_case", "边界样本", "是/否", "是", "标注时存在判定取舍的样本；本数据集中为 是 的必须写 label_note"),
        ("label_note", "标注说明", "长文本", "否", "判定依据；非边界样本可留空；边界样本必填"),
    ]
    for i, row in enumerate(flds, 5):
        for c, v in enumerate(row, 1):
            w.cell(row=i, column=c, value=v)
        grid(w, i, i, 1, 5, size=10)
        w.cell(row=i, column=1).font = Font(name=FONT, size=10, bold=True)
        w.row_dimensions[i].height = 30

    wb.save(os.path.join(OUT, "05_模拟反馈数据集_v1.0.xlsx"))
    print("saved 05_模拟反馈数据集_v1.0.xlsx")


# ---------------------------------------------------------------------------
# 06_评测记录模板_v1.0.xlsx
# ---------------------------------------------------------------------------
def build_eval_template():
    wb = Workbook()
    wb.properties.creator = "反馈闭环 Agent 项目"
    wb.properties.title = "评测记录模板 v1.0"
    wb.properties.description = "AI质量指标 + badcase + 计时 + 校验用例"

    # ---------------- 00_使用说明 ----------------
    w = wb.active
    w.title = "00_使用说明"
    w.sheet_properties.tabColor = "1F3864"
    widths(w, [22, 120])
    w.sheet_view.showGridLines = False
    title_row(w, 1, 2, "评测记录模板 v1.0 ｜ 使用说明", size=15)
    note_row(w, 2, 2, "配套《05_模拟反馈数据集_v1.0.xlsx》。先读说明，再按下面顺序填。", color="595959")
    section_row(w, 4, 2, "评测流程（每一步对应一张表）")
    steps = [
        ("Step 1", "冻结 gold：打开《05_模拟反馈数据集_v1.0.xlsx》，不要把 gold 字段复制进 AI 的 prompt。"),
        ("Step 2", "用 Dify 对《评测集_120》独立跑一遍，将 AI 原始输出填到《02_逐条对照_120》的 J–M 列（黄色）。请填中文名称：问题类型 / 退款风险 / 责任团队 / 组号。"),
        ("Step 3", "N–Q 列自动判“是/否”；到《01_指标概览》看自动汇总；到《06_分类别一致率》看各类别一致率。"),
        ("Step 4", "逐条看判错样本，在《03_badcase记录》加行，写清错误模块、根因分类、改法、是否已复测。"),
        ("Step 5", "计时实验填《04_计时记录》：同一人、同一批 120 条、同一任务定义；AI 等待时间也算。先纯人工，再 AI+人工；时间允许做第 2 轮对调顺序。"),
        ("Step 6", "工程校验填《05_校验用例》的“实际结果 / 通过 / 证据”。全过才算闭环跑通；未过的写备注。"),
        ("Step 7", "迭代：只可拿《开发集_20》调 prompt；改完以后再回来重跑 120 条，并保留每一版指标。"),
    ]
    for i, (a, b) in enumerate(steps, 5):
        box(w, i, 1, i, 1, a, bold=True, bg=SECTION, h="center")
        box(w, i, 2, i, 2, b)
        w.row_dimensions[i].height = 44 if i in (6, 7, 10) else 30

    section_row(w, 13, 2, "颜色约定")
    legend = [("黄色", "需要你填的输入（AI 输出、实际结果、计时）", INPUT),
              ("绿色", "公式自动计算，不要手改", FORMULA),
              ("橙色", "注意/条件性提示", EDGE)]
    for i, (name, desc, color) in enumerate(legend, 14):
        box(w, i, 1, i, 1, name, bold=True, bg=color, h="center")
        box(w, i, 2, i, 2, desc)

    section_row(w, 18, 2, "三条硬规矩")
    rules = [
        "① 不要看着 gold 去手工改 AI 输出；AI 原始值是多少就填多少。判错不可怕，藏错才可怕。",
        "② 不要改《05_模拟反馈数据集_v1.0.xlsx》的 gold 字段；有异议先记到备注，改分类体系要走版本号。",
        "③ 计时实验必须写清：同一人、同一批数据、同一任务定义；AI 等待时间计入；样本量小要写进局限。",
    ]
    for i, t in enumerate(rules, 19):
        box(w, i, 1, i, 2, t, bg=GRAY)
        w.row_dimensions[i].height = 26

    # ---------------- 01_指标概览 ----------------
    w = wb.create_sheet("01_指标概览")
    w.sheet_properties.tabColor = "2F5597"
    widths(w, [30, 44, 26, 18])
    w.sheet_view.showGridLines = False
    title_row(w, 1, 4, "01 指标概览 ｜ 自动汇总（AI 质量 + 耗时对比）", size=14)
    note_row(w, 2, 4, "绿色格为公式，会自动计算；只需要在 02、04 填输入。", color="595959")
    section_row(w, 3, 4, "一、AI 质量指标（120 条）")
    for c, h in enumerate(["指标", "口径 / 公式", "目标", "实测值"], 1):
        w.cell(row=4, column=c, value=h)
    grid(w, 4, 4, 1, 4, bg=HEAD, color="FFFFFF", bold=True, h="center")
    metrics = [
        ("已评估条数", "类型判定非空的样本数", "120", "=COUNTIF('02_逐条对照_120'!$N$2:$N$121,\"是\")+COUNTIF('02_逐条对照_120'!$N$2:$N$121,\"否\")"),
        ("问题类型一致率", "类型命中条数 ÷ 已评估条数", "≥90%", "=IF($D$5=0,\"\",IFERROR(COUNTIF('02_逐条对照_120'!$N$2:$N$121,\"是\")/$D$5,\"\"))"),
        ("高风险退款召回率", "gold=高且AI=高 ÷ gold=高", "≥90%", "=IF($D$5=0,\"\",IFERROR(COUNTIFS('02_逐条对照_120'!$E$2:$E$121,\"高\",'02_逐条对照_120'!$K$2:$K$121,\"高\")/COUNTIF('02_逐条对照_120'!$E$2:$E$121,\"高\"),\"\"))"),
        ("高风险退款精确率（参考）", "gold=高且AI=高 ÷ AI=高", "不设门槛", "=IF($D$5=0,\"\",IFERROR(COUNTIFS('02_逐条对照_120'!$E$2:$E$121,\"高\",'02_逐条对照_120'!$K$2:$K$121,\"高\")/COUNTIF('02_逐条对照_120'!$K$2:$K$121,\"高\"),\"\"))"),
        ("责任团队 top-1 准确率", "团队命中条数 ÷ 已评估条数", "≥85%", "=IF($D$5=0,\"\",IFERROR(COUNTIF('02_逐条对照_120'!$P$2:$P$121,\"是\")/$D$5,\"\"))"),
        ("归组准确率", "组号命中条数 ÷ 已评估条数（本表按全量 120 算；也可抽 30 条复核）", "≥85%", "=IF($D$5=0,\"\",IFERROR(COUNTIF('02_逐条对照_120'!$Q$2:$Q$121,\"是\")/$D$5,\"\"))"),
        ("类型判错条数", "类型 = 否", "记录", "=COUNTIF('02_逐条对照_120'!$N$2:$N$121,\"否\")"),
        ("边界样本类型一致率（参考）", "is_edge_case=是 的样本中的类型一致率", "不设门槛", "=IF($D$5=0,\"\",IFERROR(COUNTIFS('02_逐条对照_120'!$I$2:$I$121,\"是\",'02_逐条对照_120'!$N$2:$N$121,\"是\")/COUNTIF('02_逐条对照_120'!$I$2:$I$121,\"是\"),\"\"))"),
    ]
    for i, (name, desc, target, formula) in enumerate(metrics, 5):
        w.cell(row=i, column=1, value=name)
        w.cell(row=i, column=2, value=desc)
        w.cell(row=i, column=3, value=target)
        w.cell(row=i, column=4, value=formula)
        grid(w, i, i, 1, 3, size=10)
        grid(w, i, i, 4, 4, size=10, bg=FORMULA, h="center")
        w.cell(row=i, column=1).font = Font(name=FONT, size=10, bold=True)
        w.row_dimensions[i].height = 28
    for i in list(range(6, 11)) + [12]:
        w.cell(row=i, column=4).number_format = "0.0%"
    w.cell(row=5, column=4).number_format = "0"
    w.cell(row=11, column=4).number_format = "0"

    section_row(w, 14, 4, "二、耗时对比（来自 04_计时记录；同一人、同一批 120 条、同一任务定义）")
    for c, h in enumerate(["指标", "口径 / 公式", "目标", "实测值"], 1):
        w.cell(row=15, column=c, value=h)
    grid(w, 15, 15, 1, 4, bg=HEAD, color="FFFFFF", bold=True, h="center")
    time_metrics = [
        ("纯人工总耗时（分钟）", "条件=纯人工 的总耗时合计", "记录", "=SUMIF('04_计时记录'!$B$2:$B$5,\"纯人工\",'04_计时记录'!$E$2:$E$5)"),
        ("AI+人工总耗时（分钟）", "条件=AI+人工 的总耗时合计", "记录", "=SUMIF('04_计时记录'!$B$2:$B$5,\"AI+人工\",'04_计时记录'!$E$2:$E$5)"),
        ("耗时降低率", "1 − AI+人工 ÷ 纯人工", "≥40%", "=IF(OR($D$16=0,$D$17=0),\"\",1-$D$17/$D$16)"),
        ("纯人工单条均值（分钟）", "总耗时 ÷ 处理条数", "记录", "=IF($D$16=0,\"\",IFERROR($D$16/SUMIF('04_计时记录'!$B$2:$B$5,\"纯人工\",'04_计时记录'!$F$2:$F$5),\"\"))"),
        ("AI+人工单条均值（分钟）", "总耗时 ÷ 处理条数", "记录", "=IF($D$17=0,\"\",IFERROR($D$17/SUMIF('04_计时记录'!$B$2:$B$5,\"AI+人工\",'04_计时记录'!$F$2:$F$5),\"\"))"),
        ("耗时验收结论", "按 ≥40% 自动判定", "—", "=IF($D$18=\"\",\"\",IF($D$18>=0.4,\"达标\",\"未达标\"))"),
    ]
    for i, (name, desc, target, formula) in enumerate(time_metrics, 16):
        w.cell(row=i, column=1, value=name)
        w.cell(row=i, column=2, value=desc)
        w.cell(row=i, column=3, value=target)
        w.cell(row=i, column=4, value=formula)
        grid(w, i, i, 1, 3, size=10)
        grid(w, i, i, 4, 4, size=10, bg=FORMULA, h="center")
        w.cell(row=i, column=1).font = Font(name=FONT, size=10, bold=True)
        w.row_dimensions[i].height = 26
    w.cell(row=18, column=4).number_format = "0.0%"
    for i in [16, 17, 19, 20]:
        w.cell(row=i, column=4).number_format = "0.0"

    section_row(w, 23, 4, "三、结论与局限（手填，面试讲的时候要用）")
    w.cell(row=24, column=1, value="一句话结论")
    box(w, 24, 2, 24, 4, "", bg=INPUT)
    w.cell(row=25, column=1, value="局限与备注")
    box(w, 25, 2, 25, 4, "", bg=INPUT)
    for r in (24, 25):
        w.cell(row=r, column=1).font = Font(name=FONT, size=10, bold=True)
        w.cell(row=r, column=1).border = BORDER
        w.cell(row=r, column=1).alignment = Alignment(vertical="center")
        w.row_dimensions[r].height = 50
    note_row(w, 27, 4, "工程硬校验看《05_校验用例》：全过才算闭环跑通；归组/风险/分派的错例都从 02 表里筛“否”来找。", color="595959")

    # ---------------- 02_逐条对照_120 ----------------
    w = wb.create_sheet("02_逐条对照_120")
    w.sheet_properties.tabColor = "375623"
    hdr = ["feedback_uid\n编号", "渠道", "原始反馈 raw_text", "Gold\n问题类型", "Gold\n退款风险", "Gold\n责任团队",
           "Gold\n组号", "Gold\n组标题", "边界\n样本", "AI\n问题类型", "AI\n退款风险", "AI\n责任团队", "AI\n组号",
           "类型\n命中", "风险\n命中", "团队\n命中", "组\n命中", "复核备注"]
    widths(w, [11, 14, 52, 12, 8, 9, 7, 20, 6, 12, 8, 9, 7, 7, 7, 7, 6, 28])
    w.sheet_view.zoomScale = 85
    for c, h in enumerate(hdr, 1):
        w.cell(row=1, column=c, value=h)
    grid(w, 1, 1, 1, 18, bg=HEAD, color="FFFFFF", bold=True, h="center")
    w.row_dimensions[1].height = 34
    for i, item in enumerate(EVAL, 2):
        g = GROUP_BY_ID[item["gid"]]
        base = [item["uid"], CHANNELS[item["uid"].split("-")[0]], item["text"], item["typ"], item["risk"],
                item["owner"], item["gid"], g[1], item["edge"]]
        for c, v in enumerate(base, 1):
            w.cell(row=i, column=c, value=v)
        for c in range(10, 14):
            w.cell(row=i, column=c, value=None)
        w.cell(row=i, column=14, value=f'=IF($J{i}="","",IF($J{i}=$D{i},"是","否"))')
        w.cell(row=i, column=15, value=f'=IF($K{i}="","",IF($K{i}=$E{i},"是","否"))')
        w.cell(row=i, column=16, value=f'=IF($L{i}="","",IF($L{i}=$F{i},"是","否"))')
        w.cell(row=i, column=17, value=f'=IF($M{i}="","",IF($M{i}=$G{i},"是","否"))')
        grid(w, i, i, 1, 18, size=10)
        w.cell(row=i, column=1).font = Font(name=FONT, size=10, bold=True)
        w.row_dimensions[i].height = 30
        for c in range(10, 14):
            w.cell(row=i, column=c).fill = PatternFill("solid", fgColor=INPUT)
        for c in range(14, 18):
            w.cell(row=i, column=c).fill = PatternFill("solid", fgColor=FORMULA)
            w.cell(row=i, column=c).alignment = Alignment(horizontal="center", vertical="center")
        if item["edge"] == "是":
            w.cell(row=i, column=9).fill = PatternFill("solid", fgColor=EDGE)
    w.freeze_panes = "D2"
    w.auto_filter.ref = "A1:R121"

    # data validations for AI columns
    type_dv = DataValidation(type="list", formula1='"功能缺陷,性能与稳定性,支付与退款,账号与权限,物流与交付,服务体验,咨询与建议"', allow_blank=True)
    type_dv.promptTitle = "AI 问题类型"
    type_dv.prompt = "请填写中文名称（如 支付与退款）"
    type_dv.error = "请选择 7 类之一"
    type_dv.errorTitle = "取值不合法"
    w.add_data_validation(type_dv)
    type_dv.add("J2:J121")

    risk_dv = DataValidation(type="list", formula1='"高,中,低"', allow_blank=True)
    w.add_data_validation(risk_dv)
    risk_dv.add("K2:K121")

    owner_dv = DataValidation(type="list", formula1='"产品,运营,客服,销售,待确认"', allow_blank=True)
    w.add_data_validation(owner_dv)
    owner_dv.add("L2:L121")

    gid_dv = DataValidation(type="list", formula1='"' + ",".join(ALL_GROUPS) + '"', allow_blank=True)
    gid_dv.promptTitle = "AI 组号"
    gid_dv.prompt = "填 G01–G31；新组由人评审后登记"
    w.add_data_validation(gid_dv)
    gid_dv.add("M2:M121")

    # conditional format 是/否
    green_fill = PatternFill("solid", start_color="C6EFCE", end_color="C6EFCE")
    green_font = Font(color="006100", name=FONT, size=10)
    red_fill = PatternFill("solid", start_color="FFC7CE", end_color="FFC7CE")
    red_font = Font(color="9C0006", name=FONT, size=10)
    w.conditional_formatting.add("N2:Q121", CellIsRule(operator="equal", formula=['"是"'], fill=green_fill, font=green_font))
    w.conditional_formatting.add("N2:Q121", CellIsRule(operator="equal", formula=['"否"'], fill=red_fill, font=red_font))

    # ---------------- 03_badcase记录 ----------------
    w = wb.create_sheet("03_badcase记录")
    w.sheet_properties.tabColor = "C00000"
    widths(w, [8, 12, 40, 14, 18, 22, 22, 36, 40, 12, 30, 14, 14])
    w.sheet_view.showGridLines = False
    b_hdr = ["编号", "原反馈ID", "问题摘要（一句话）", "错误模块", "错误类型", "AI 输出", "Gold 值",
             "错因分析", "改法（prompt/规则/数据）", "是否已复测", "复测结果", "记录日期", "负责人"]
    for c, h in enumerate(b_hdr, 1):
        w.cell(row=1, column=c, value=h)
    grid(w, 1, 1, 1, len(b_hdr), bg=HEAD, color="FFFFFF", bold=True, h="center")
    w.row_dimensions[1].height = 34
    w.freeze_panes = "A2"
    w.auto_filter.ref = "A1:M101"
    # 空行也先套上样式，方便直接填
    for r in range(2, 101):
        grid(w, r, r, 1, len(b_hdr), size=10)
        w.row_dimensions[r].height = 24
    dv_mod = DataValidation(type="list", formula1='"问题类型,退款风险,责任团队,问题组,格式/解析,其他"', allow_blank=True)
    w.add_data_validation(dv_mod)
    dv_mod.add("D2:D101")
    dv_err = DataValidation(type="list", formula1='"边界模糊,语义误判,上下文不足,规则冲突,归组过粗或过细,风险漏判,分派歧义,格式/解析错误,其他"', allow_blank=True)
    w.add_data_validation(dv_err)
    dv_err.add("E2:E101")
    dv_retest = DataValidation(type="list", formula1='"是,否,不适用"', allow_blank=True)
    w.add_data_validation(dv_retest)
    dv_retest.add("J2:J101")
    note_row(w, 1 + 101, 13, "建议至少记录 10 条 badcase：每条写清错因与改法，复测后在 02 表重跑同一条，确认是否修好。", color="595959")

    # ---------------- 04_计时记录 ----------------
    w = wb.create_sheet("04_计时记录")
    w.sheet_properties.tabColor = "BF8F00"
    widths(w, [8, 14, 10, 10, 16, 10, 18, 18, 36])
    w.sheet_view.showGridLines = False
    t_hdr = ["编号", "条件", "轮次", "是否完成", "总耗时（分钟）", "处理条数", "单条均值（分钟）", "AI 等待时间是否已计入", "备注"]
    for c, h in enumerate(t_hdr, 1):
        w.cell(row=1, column=c, value=h)
    grid(w, 1, 1, 1, 9, bg=HEAD, color="FFFFFF", bold=True, h="center")
    w.row_dimensions[1].height = 32
    presets = [
        ("R-01", "纯人工", "第1轮", "否", None, None, "—", ""),
        ("R-02", "AI+人工", "第1轮", "否", None, None, "是", "AI 等待时间必须计入"),
        ("R-03", "AI+人工", "第2轮", "否", None, None, "是", "可选：顺序对调，减少学习效应"),
        ("R-04", "纯人工", "第2轮", "否", None, None, "—", "可选：顺序对调，减少学习效应"),
    ]
    for i, (rid, cond, rnd, done, mins, cnt, wait, memo) in enumerate(presets, 2):
        w.cell(row=i, column=1, value=rid)
        w.cell(row=i, column=2, value=cond)
        w.cell(row=i, column=3, value=rnd)
        w.cell(row=i, column=4, value=done)
        w.cell(row=i, column=5, value=mins)
        w.cell(row=i, column=6, value=cnt)
        w.cell(row=i, column=7, value=f'=IF(OR($E{i}="",$F{i}=""),"",$E{i}/$F{i})')
        w.cell(row=i, column=8, value=wait)
        w.cell(row=i, column=9, value=memo)
        grid(w, i, i, 1, 9, size=10)
        for c in [5, 6]:
            w.cell(row=i, column=c).fill = PatternFill("solid", fgColor=INPUT)
        w.cell(row=i, column=7).fill = PatternFill("solid", fgColor=FORMULA)
        w.cell(row=i, column=7).alignment = Alignment(horizontal="center", vertical="center")
        for c in [4, 8]:
            w.cell(row=i, column=c).fill = PatternFill("solid", fgColor=INPUT)
            w.cell(row=i, column=c).alignment = Alignment(horizontal="center", vertical="center")
        w.cell(row=i, column=7).number_format = "0.00"
        w.cell(row=i, column=5).number_format = "0.0"
        w.row_dimensions[i].height = 24
    dv_cond = DataValidation(type="list", formula1='"纯人工,AI+人工"', allow_blank=True)
    w.add_data_validation(dv_cond)
    dv_cond.add("B2:B5")
    dv_rnd = DataValidation(type="list", formula1='"第1轮,第2轮"', allow_blank=True)
    w.add_data_validation(dv_rnd)
    dv_rnd.add("C2:C5")
    dv_done = DataValidation(type="list", formula1='"是,否"', allow_blank=True)
    w.add_data_validation(dv_done)
    dv_done.add("D2:D5")
    dv_wait = DataValidation(type="list", formula1='"是,否,—"', allow_blank=True)
    w.add_data_validation(dv_wait)
    dv_wait.add("H2:H5")
    notes = [
        "计时规则：同一人、同一批 120 条、同一任务定义（阅读→分类→归组→填表→分派）；AI 等待时间也计入。",
        "建议顺序：R-01 纯人工 → R-02 AI+人工；时间允许再按 R-03 / R-04 对调顺序做第 2 轮，减轻学习效应。",
        "记录“总耗时（分钟）”：从开始读第 1 条到完成最后 1 条，中途休息要写在备注并从计时里扣除（或全程不间断）。",
        "如果只做 1 轮，把 R-03 / R-04 的“是否完成”留“否”，并说明局限（如单次测量、学习效应、样本量）。",
        "汇总自动在《01_指标概览》第二节；原始计时截图/录屏建议留在项目文件夹，不要只写一个结果数字。",
    ]
    for j, t in enumerate(notes, 1):
        row = 7 + j
        box(w, row, 1, row, 9, t, size=10, bg=GRAY if j == 1 else None)
        w.row_dimensions[row].height = 24

    # ---------------- 05_校验用例 ----------------
    w = wb.create_sheet("05_校验用例")
    w.sheet_properties.tabColor = "7030A0"
    widths(w, [8, 10, 24, 34, 46, 30, 10, 22])
    w.sheet_view.showGridLines = False
    c_hdr = ["用例ID", "模块", "场景", "输入 / 前置", "预期结果", "实际结果", "通过（是/否）", "证据 / 备注"]
    for c, h in enumerate(c_hdr, 1):
        w.cell(row=1, column=c, value=h)
    grid(w, 1, 1, 1, 8, bg=HEAD, color="FFFFFF", bold=True, h="center")
    w.row_dimensions[1].height = 30
    cases = [
        ("TC-01", "校验", "必填-缺问题类型", "AI 输出缺 problem_type", "拦截、不写入；进入异常队列并提示缺字段"),
        ("TC-02", "校验", "必填-缺责任团队（未分配）", "owner_team 为空", "拦截、进入异常队列，不能进入“已分配”状态"),
        ("TC-03", "校验", "无效组号", 'group_id = "G999"', "拒绝写入，提示无效组号，进入异常队列"),
        ("TC-04", "校验", "枚举非法", 'problem_type = "其他"', "拦截并提示可选值"),
        ("TC-05", "校验", "空文本", 'raw_text = ""', "拦截"),
        ("TC-06", "幂等", "首次写入", "新 feedback_uid = APP-001", "新增 1 行，返回 created"),
        ("TC-07", "幂等", "重复写入同一 uid", "再次写入 APP-001", "不新增行，upsert 更新原行；总行数仍为 1，返回 updated"),
        ("TC-08", "幂等", "同一 uid 内容变化", "同一 feedback_uid，分类不同", "不新增行，覆盖为最新 AI 值并保留审计记录"),
        ("TC-09", "人工复核", "人工修改标签", "ai_problem_type 由 T2 改为 T5", "保存原 AI 值、final 值、修改人、时间、原因"),
        ("TC-10", "人工复核", "合并 / 拆分问题组", "合并 2 组或从组中拆出 1 条", "group_id 更新，组历史可追溯（操作人/时间/原值）"),
        ("TC-11", "提醒", "每日两次", "09:30 / 17:30 定时触发", "仅推未处理待办，已处理不重复推送"),
        ("TC-12", "写回", "飞书写回超时", "调用飞书 API 超时", "有上限重试；仍失败则进入异常队列，本地保留结果"),
        ("TC-13", "写回", "超时后重试", "对同一批数据重试写入", "不产生重复行（与 TC-07 同一幂等键）"),
    ]
    for i, (cid, mod, scene, inp, expect) in enumerate(cases, 2):
        w.cell(row=i, column=1, value=cid)
        w.cell(row=i, column=2, value=mod)
        w.cell(row=i, column=3, value=scene)
        w.cell(row=i, column=4, value=inp)
        w.cell(row=i, column=5, value=expect)
        w.cell(row=i, column=6, value=None)
        w.cell(row=i, column=7, value=None)
        w.cell(row=i, column=8, value=None)
        grid(w, i, i, 1, 8, size=10)
        w.cell(row=i, column=1).font = Font(name=FONT, size=10, bold=True)
        for c in [6, 7, 8]:
            w.cell(row=i, column=c).fill = PatternFill("solid", fgColor=INPUT)
        w.cell(row=i, column=7).alignment = Alignment(horizontal="center", vertical="center")
        w.row_dimensions[i].height = 34
    dv_pass = DataValidation(type="list", formula1='"是,否"', allow_blank=True)
    w.add_data_validation(dv_pass)
    dv_pass.add("G2:G14")
    w.freeze_panes = "A2"
    note_row(w, 16, 8, "P0 必做：TC-01～TC-07 + TC-09 + TC-11；其余为完整闭环的补充。全过才算是“工程上打通”。", color="595959")
    w.row_dimensions[16].height = 20

    # ---------------- 06_分类别一致率 ----------------
    w = wb.create_sheet("06_分类别一致率")
    w.sheet_properties.tabColor = "2E75B6"
    widths(w, [22, 14, 14, 14, 14, 16, 18])
    w.sheet_view.showGridLines = False
    title_row(w, 1, 7, "06 分类别一致率（自动，按 gold 问题类型）")
    h2 = ["问题类型", "Gold 条数", "命中条数", "一致率", "判错条数", "AI 预测条数", "精确率（参考）"]
    for c, h in enumerate(h2, 1):
        w.cell(row=3, column=c, value=h)
    grid(w, 3, 3, 1, 7, bg=HEAD, color="FFFFFF", bold=True, h="center")
    for i, t in enumerate(TYPES, 4):
        name = t[1]
        w.cell(row=i, column=1, value=name)
        w.cell(row=i, column=2, value=f'=COUNTIF(\'02_逐条对照_120\'!$D$2:$D$121,$A{i})')
        w.cell(row=i, column=3, value=f'=COUNTIFS(\'02_逐条对照_120\'!$D$2:$D$121,$A{i},\'02_逐条对照_120\'!$N$2:$N$121,"是")')
        w.cell(row=i, column=4, value=f'=IFERROR(C{i}/(C{i}+COUNTIFS(\'02_逐条对照_120\'!$D$2:$D$121,$A{i},\'02_逐条对照_120\'!$N$2:$N$121,"否")),"")')
        w.cell(row=i, column=5, value=f'=COUNTIFS(\'02_逐条对照_120\'!$D$2:$D$121,$A{i},\'02_逐条对照_120\'!$N$2:$N$121,"否")')
        w.cell(row=i, column=6, value=f'=COUNTIF(\'02_逐条对照_120\'!$J$2:$J$121,$A{i})')
        w.cell(row=i, column=7, value=f'=IFERROR(COUNTIFS(\'02_逐条对照_120\'!$D$2:$D$121,$A{i},\'02_逐条对照_120\'!$J$2:$J$121,$A{i})/F{i},"")')
        grid(w, i, i, 1, 7, size=10)
        w.cell(row=i, column=1).font = Font(name=FONT, size=10, bold=True)
        w.cell(row=i, column=4).number_format = "0.0%"
        w.cell(row=i, column=7).number_format = "0.0%"
    w.cell(row=11, column=1, value="合计")
    w.cell(row=11, column=2, value="=SUM(B4:B10)")
    w.cell(row=11, column=3, value="=SUM(C4:C10)")
    w.cell(row=11, column=4, value='=IFERROR(C11/(C11+E11),"")')
    w.cell(row=11, column=5, value="=SUM(E4:E10)")
    w.cell(row=11, column=6, value="=SUM(F4:F10)")
    w.cell(row=11, column=7, value='=IFERROR(SUM(C4:C10)/F11,"")')
    grid(w, 11, 11, 1, 7, size=10, bold=True, bg=FORMULA)
    w.cell(row=11, column=4).number_format = "0.0%"
    w.cell(row=11, column=7).number_format = "0.0%"
    note_row(w, 13, 7, "一致率 = 命中 ÷ 已评估条数（填完 120 条时等于 ÷ Gold 条数）；精确率（参考） = 该类预测中对的 ÷ AI 预测为该类的条数。混淆矩阵可在 02 表用筛选/数据透视表查看。", color="595959")

    # calc on load
    try:
        wb.calculation.fullCalcOnLoad = True
    except Exception:
        pass
    wb.save(os.path.join(OUT, "06_评测记录模板_v1.0.xlsx"))
    print("saved 06_评测记录模板_v1.0.xlsx")


if __name__ == "__main__":
    build_dataset()
    build_eval_template()
