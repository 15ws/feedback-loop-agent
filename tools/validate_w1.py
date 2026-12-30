# -*- coding: utf-8 -*-
"""对生成的 W1 xlsx 做结构/一致性检查。"""
import os
from collections import Counter
from pathlib import Path
from openpyxl import load_workbook

BASE = Path(__file__).resolve().parents[1]
DS = os.path.join(BASE, "05_模拟反馈数据集_v1.0.xlsx")
EV = os.path.join(BASE, "06_评测记录模板_v1.0.xlsx")

valid_types = {"功能缺陷", "性能与稳定性", "支付与退款", "账号与权限", "物流与交付", "服务体验", "咨询与建议"}
valid_risks = {"高", "中", "低"}
valid_owners = {"产品", "运营", "客服", "销售", "待确认"}
valid_channels = {"应用商店评论", "客服工单", "社群问卷", "销售/客户成功"}


def check_dataset():
    wb = load_workbook(DS, data_only=False)
    expected = ["说明", "评测集_120", "开发集_20", "问题组字典", "分类体系", "字段说明"]
    assert wb.sheetnames == expected, wb.sheetnames
    w = wb["评测集_120"]
    headers = [w.cell(row=1, column=c).value for c in range(1, 12)]
    assert headers[0].startswith("feedback_uid") and headers[-1].startswith("label_note"), headers
    ev = []
    for r in range(2, 122):
        row = [w.cell(row=r, column=c).value for c in range(1, 12)]
        assert all(row[i] is not None for i in [0, 1, 2, 3, 4, 5, 6, 7, 8, 9]), (r, row)
        ev.append(row)
    assert len(ev) == 120

    wd = wb["开发集_20"]
    dev = [[wd.cell(row=r, column=c).value for c in range(1, 12)] for r in range(2, 22)]
    assert len(dev) == 20 and all(x[0] for x in dev)

    uids = [x[0] for x in ev] + [x[0] for x in dev]
    assert len(uids) == len(set(uids)) == 140
    assert all(x[1] in valid_channels and x[4] in valid_types and x[5] in valid_risks and x[6] in valid_owners for x in ev + dev)
    assert all(x[9] in ("是", "否") for x in ev + dev)

    wg = wb["问题组字典"]
    group_ids = [wg.cell(row=r, column=1).value for r in range(5, 36)]
    assert len(group_ids) == 31 and all(str(g).startswith("G") for g in group_ids)
    assert {x[7] for x in ev + dev} <= set(group_ids), set(x[7] for x in ev + dev) - set(group_ids)
    cnt_ev = Counter(x[7] for x in ev)
    for gid in group_ids:
        assert cnt_ev[gid] >= 1, ("no eval item for", gid)
    # 组字典中的条数与数据一致
    for r in range(5, 36):
        gid = wg.cell(row=r, column=1).value
        assert wg.cell(row=r, column=6).value == cnt_ev[gid], (gid, wg.cell(row=r, column=6).value, cnt_ev[gid])

    edges = [x for x in ev if x[9] == "是"]
    assert len(edges) == 28 and all(x[10] and str(x[10]).strip() for x in edges), len(edges)
    for x in ev:
        if x[9] == "否":
            pass
    print("DATASET OK")
    print("sheets:", wb.sheetnames)
    print("eval rows:", len(ev), "dev rows:", len(dev), "uids unique:", len(set(uids)))
    print("type counts:", dict(Counter(x[4] for x in ev)))
    print("risk counts:", dict(Counter(x[5] for x in ev)))
    print("owner counts:", dict(Counter(x[6] for x in ev)))
    print("channel counts:", dict(Counter(x[1] for x in ev)))
    print("edge count:", len(edges), "edge share:", round(len(edges) / len(ev) * 100, 1))
    print("group single-eval:", sorted([g for g in group_ids if cnt_ev[g] == 1]))
    print("group counts:", dict(sorted(cnt_ev.items())))
    return ev, dev


def check_template():
    wb = load_workbook(EV, data_only=False)
    expected = ["00_使用说明", "01_指标概览", "02_逐条对照_120", "03_badcase记录", "04_计时记录", "05_校验用例", "06_分类别一致率"]
    assert wb.sheetnames == expected, wb.sheetnames
    w = wb["02_逐条对照_120"]
    assert [w.cell(row=1, column=c).value.replace("\n", "/") for c in range(1, 19)][0].startswith("feedback_uid")
    assert w.max_row == 121, w.max_row
    assert w.cell(row=2, column=14).value == '=IF($J2="","",IF($J2=$D2,"是","否"))'
    assert w.cell(row=121, column=17).value == '=IF($M121="","",IF($M121=$G121,"是","否"))'
    assert len(w.data_validations.dataValidation) >= 4, len(w.data_validations.dataValidation)
    assert w.freeze_panes == "D2" and w.auto_filter.ref == "A1:R121"

    w1 = wb["01_指标概览"]
    fcount = 0
    for row in w1.iter_rows():
        for c in row:
            if isinstance(c.value, str) and c.value.startswith("="):
                fcount += 1
    assert fcount == 14, fcount

    w4 = wb["04_计时记录"]
    assert w4.cell(row=2, column=2).value == "纯人工"
    assert w4.cell(row=2, column=7).value.startswith("=IF(")
    assert w4.cell(row=5, column=2).value == "纯人工"

    w5 = wb["05_校验用例"]
    assert w5.cell(row=14, column=1).value == "TC-13"

    w6 = wb["06_分类别一致率"]
    assert w6.cell(row=4, column=1).value == "功能缺陷"

    print("TEMPLATE OK")
    print("sheets:", wb.sheetnames)
    print("formula cells in 01:", fcount)
    print("DVs in 02:", len(w.data_validations.dataValidation))
    return wb


if __name__ == "__main__":
    check_dataset()
    check_template()
