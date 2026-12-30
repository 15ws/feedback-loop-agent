<div align="center">

# Feedback Loop Agent · 回响

### 多渠道反馈洞察与任务协同 AI Agent

把应用商店评论、客服工单、社群问卷、销售/客户成功反馈，变成飞书多维表格里**有类型、有风险、有负责人、可跟进**的任务。

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![Tests](https://img.shields.io/badge/tests-28%20passed-2ea44f)
![Eval](https://img.shields.io/badge/EVAL--120-Dify%20v1.0-0f766e)
![Status](https://img.shields.io/badge/status-working%20prototype-f59e0b)

个人项目 · 模拟场景 · 全部反馈为虚构数据 · 不是生产系统

</div>

> **一句话：** AI 负责语义分类和归组，Python 负责校验、幂等、审计和写回，人只处理需要判断的高风险与例外。

![工作台](w2/prototype/previews/01_dashboard.png)

<details>
<summary>查看其余 5 屏预览</summary>

![反馈列表](w2/prototype/previews/02_inbox.png)
![复核详情](w2/prototype/previews/03_detail_APP-003.png)
![问题组工作台](w2/prototype/previews/04_groups_G02.png)
![异常队列](w2/prototype/previews/05_exceptions.png)
![自动更新设置](w2/prototype/previews/06_settings.png)

</details>

## 项目要解决什么

产品、运营、客服、销售各自从不同渠道收到反馈：同一件事说法不同，是否涉及退款、该哪个团队负责、有没有重复，往往没人能一眼看清。

我把它拆成三个真实的产品问题：

1. **分类之后没人信**：模型说“高风险”，依据是什么？人改过之后，原值还在吗？
2. **写表容易写乱**：同一条反馈跑两次会不会变两行？无效组号、缺失字段会不会直接污染多维表格？
3. **分派之后没人跟进**：哪些还没处理？谁来提醒？会不会重复刷屏？

这是一个明确标注为**模拟场景**的个人项目：120 条评测反馈和 20 条开发反馈均为虚构，没有真实用户访谈或真实业务收益。

## 做了什么

| 层 | 实现 |
|---|---|
| 数据与口径 | 7 类问题类型、3 档退款风险、5 类责任团队、31 个问题组；120 条评测集 + 20 条开发集；28 条边界样本及标注说明 |
| 语义处理 | Dify Workflow v1：输入清洗 → 大模型分类 → 结构化输出 → 引文/组号/枚举校验 → 人工复核闸门 |
| 确定性控制 | Python：输入校验、独立复核、`feedback_uid` 唯一键、幂等 upsert、人工修改双值留档、组变更历史、异常队列、重试上限 |
| 协作落地 | 飞书多维表格写回、09:30 / 17:30 群机器人提醒、Windows 计划任务、本地 SQLite 作为状态与审计源 |
| 原型 | 6 屏可点击 HTML 高保真原型（筛选、复核表单、移组/合并/拆分、异常队列、设置）；Figma 版为静态可编辑层的六屏原型 |
| 评测与复盘 | 真实 Dify v1.0 的 120 条逐条对照、13 条 badcase 分析、7 条确定性规则同集回放、DEV-20 API 检查、一页 case study |

## 真实评测结果

评测对象是 **真实 Dify v1.0 的 120 条 API 输出**，逐条对照固定 gold。`v1.1 规则回放`是看错例后写的窄规则在同一批数据上的离线复测，不是新模型、不是新 prompt，也不是线上或泛化结果。

| EVAL-120 指标 | 真实 Dify v1.0 | v1.1 规则同集回放 |
|---|---:|---:|
| 问题类型一致率 | 120/120 · **100%** | 120/120 · **100%** |
| 退款风险一致率 | 109/120 · **90.83%** | 117/120 · **97.50%** |
| 高风险退款召回 | 19/21 · **90.48%** | 21/21 · **100%** |
| 责任团队 Top-1 | 118/120 · **98.33%** | 119/120 · **99.17%** |
| 归组准确率 | 118/120 · **98.33%** | 119/120 · **99.17%** |
| 四字段全对 | 107/120 · **89.17%** | 116/120 · **96.67%** |

13 条错例中，7 条规则回放修了 9 条，留 4 条口径冲突待重标。召回率为 100% 的同时精确率为 95.45%（21/22），不是“零错误”。

> **两条硬边界**
>
> - **计时实验未执行**：没有真人完成“同一个人、同一批 120 条、AI 等待计入”的对照实验。原计划的 **42.1%** 是示例目标，**不能宣称**节省 42.1% 或省时 ≥40%。
> - **同集回放不等于泛化**：v1.1 不是新模型，不是新 prompt，不是线上效果；4 条 EVAL 口径冲突和 1 条 DEV-20 新冲突仍需重标。

完整口径、混淆矩阵、分片、Wilson 区间和逐条证据见 [W4 评测报告](<w4/W4_评测报告_v1.0.md>) 与 [evaluation.json](w4/results/evaluation.json)。

## 演示入口

### 1）HTML 可点击原型（最完整）

直接用 Chrome / Edge 打开 [`w2/prototype/index.html`](w2/prototype/index.html)，无需构建或服务器。演示数据为 **W1 gold 占位**，不是真实 Dify 输出，页面顶部有明确标注。

3 分钟主线：

1. **工作台**：看 120 条、待复核 21、高风险 21、31 个组；
2. **反馈列表**：筛选高风险 → 打开 `APP-003` 重复扣款；
3. 在详情里修改字段并保存 → 必须填原因 → 看 AI 原值与人工值并存、审计记录出现；
4. **问题组工作台**：移组 / 合并 / 拆分为新组（新组待登记）；
5. **异常队列**：无效组号、未分配、模型字段缺失、飞书写回失败；
6. **自动更新设置**：四渠道、09:30 / 17:30、只提醒未处理。

交互只存在浏览器内存里，不会修改任何 xlsx、SQLite 或飞书数据。9 组交互回归见 [test_w2_prototype.py](tools/test_w2_prototype.py)。

### 2）Figma 可编辑原型（用于设计评审）

六屏已通过 `html.to.design` 导入为可编辑的 Figma 图层。导入时被添加的 `127.0.0.1` URL 交互、自链接和文字范围超链接，由仓库内的本地 Figma Desktop 插件修复为原生 `Navigate to`。

> ```text
> Figma Desktop → Plugins → Development → FeedbackLoop Figma Link Fixer
> ```

Figma 版只还原**页面与跳转**，不包含 HTML 版的筛选、表单、toast、审计等动态交互。插件安装、重跑、保存与分享步骤见 [figma_link_fixer/README.md](w2/prototype/figma_link_fixer/README.md)，导入素材和排查记录见 [figma_import/README.md](w2/prototype/figma_import/README.md)。仓库不包含原始个人 Figma 文件或 `.fig` 导出。

## 架构

```mermaid
flowchart LR
    A["EVAL-120 / DEV-20<br/>xlsx 输入 + gold"] --> B["Python runner<br/>run_w3.ps1 run"]
    B --> C["Dify Workflow v1<br/>归一化 → LLM → 解析校验"]
    C --> D{"独立校验<br/>+ 复核闸门"}
    D -->|"结构/枚举/组号/模型错误"| X["exceptions 异常队列"]
    D -->|"合法结果"| E[("SQLite 反馈库<br/>审计 / 组历史 / 提醒记录")]
    E --> F["飞书多维表格<br/>feedback_uid upsert"]
    E --> G["09:30 / 17:30 提醒器"]
    G --> H["飞书群机器人"]
    E --> I["人工复核<br/>保留 ai_* + 修改 final_*"]
    I --> F
    D -->|"owner=待确认"| X
```

**设计原则：AI 管语义，代码管确定性。**

- Dify 只负责“这条反馈像什么类型、风险、团队和组”，以及给出原文引文和置信度；
- 缺字段、非法枚举、未登记组号、证据不在原文、风险与团队冲突，由 Python 重新检查；格式错误最多重试 2 次，仍失败就进异常队列，不裸写飞书；
- 每条固定 `feedback_uid = 渠道 + 原始消息 ID`，重跑是 upsert 而不是重插；
- 模型原始值存 `ai_*`，人工生效值存 `final_*`；人工改动必须填原因并写审计记录；
- 只提醒 `待处理 / 处理中` 的反馈，同一时间槽发送成功后写 `last_reminded_at`，不会重复刷屏；
- 飞书写回失败最多重试 2 次，仍失败保留在本地并进入 `write_failed` 异常队列。

## 仓库结构

```text
feedback-loop-agent/
├─ 01_项目计划.md               # 4 周范围、指标、里程碑
├─ 02_项目章程一页纸.md         # 问题、目标、边界
├─ 03_分类体系与字段字典.md     # 7 类型 × 3 风险 × 5 团队 × 31 组、字段与校验
├─ 04_标注手册.md               # 七步标注法、边界样本、QA
├─ 05_模拟反馈数据集_v1.0.xlsx  # 120 EVAL + 20 DEV + 字典
├─ 06_评测记录模板_v1.0.xlsx    # 可复用评测模板
├─ tools/                       # 数据源、xlsx/Dify/原型生成器、自测
├─ w2/
│  ├─ prototype/                # 可点击 HTML 六屏原型 + 预览图
│  ├─ dify/                     # Dify DSL 0.7.0、prompt、schema、代码节点
│  └─ README.md
├─ w3/
│  ├─ feedback_ops/             # Python 包：runner / 校验 / SQLite / 飞书 / 提醒
│  ├─ scripts/                  # run_w3.ps1、Windows 计划任务注册
│  ├─ tests/                    # 16 个反馈链路测试
│  ├─ artifacts/                # 离线演示 + 真实联调 + 提醒记录
│  └─ runtime/feedback_ops_prod.sqlite3  # W4 证据库（仅虚构数据）
└─ w4/
   ├─ W4_评测报告_v1.0.md
   ├─ W4_case_study_1page.pdf
   ├─ results/                  # evaluation.json、实测 xlsx、DEV-20 输出
   ├─ timing/                   # 两份空白的计时实验工作簿
   └─ retest/                   # 确定性规则与指标计算
```

核心文档：

- [W2 交付说明](w2/README.md) · [Dify 工作流说明](w2/dify/README.md)
- [W3 交付说明](w3/README.md) · [W3 验收记录](w3/artifacts/10_acceptance.md)
- [W4 交付总览](w4/README.md) · [W4 评测报告](<w4/W4_评测报告_v1.0.md>) · [一页 Case Study](w4/W4_case_study_1page.pdf)
- [badcase 分析](w4/W4_badcase分析_v1.0.md) · [prompt 建议稿（未上线）](w4/W4_prompt改动建议_v1.1.md) · [计时实验操作包（未执行）](w4/W4_计时实验操作包.md)

## 快速开始

**环境：** Python 3.10+；原型预览用 Chrome / Edge；调度脚本和 Excel 重算为 Windows 可选能力。除前端静态原型外，主要代码不依赖 Node。

```powershell
# 1. 准备环境（Windows PowerShell）
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt

# macOS / Linux：source .venv/bin/activate
```

### 离线跑通 W3（不需要任何密钥）

默认模式是 `stub / sim / capture`：用明确标注的 gold 占位 oracle 驱动同一套校验和写表逻辑，写入本地模拟飞书，不访问网络，不是模型成绩。

```powershell
python -X utf8 -m w3.feedback_ops.cli init
python -X utf8 -m w3.feedback_ops.cli run --dataset eval --limit 3
python -X utf8 -m w3.feedback_ops.cli status
```

全量 120 条：

```powershell
python -X utf8 -m w3.feedback_ops.cli run --dataset eval --report w3/artifacts/run_local.json
```

默认读写 `w3/runtime/feedback_ops.sqlite3`，不会覆盖作为 W4 证据的 `feedback_ops_prod.sqlite3`。其余命令见 [W3 交付说明](w3/README.md)。

### 验证

```powershell
python -X utf8 -m pytest -q w3/tests/test_feedback_ops.py w4/tests/test_w4_retest.py -p no:cacheprovider
python -X utf8 w4/tools/verify_w4.py
python -X utf8 tools/validate_w1.py
```

当前仓库的验证结果：W3 16 项 + W4 12 项 = **28 passed**；W4 最终验收 **113 checks passed**；W1 数据/模板结构校验通过；Dify 工作流自测 59 checks（本机若有参考 validator；没有则跳过该项，其余 58 项通过）。

## 接上真实 Dify / 飞书

密钥从不入库。复制 [`.env.example`](w3/.env.example) 为 `w3/.env`（已被 `.gitignore` 忽略），再按需填值。默认离线模式不需要任何环境变量。

| 服务 | 必需配置 | 说明 |
|---|---|---|
| Dify | `W3_DIFY_MODE=api`、`DIFY_API_BASE`、`DIFY_API_KEY`、`DIFY_USER` | 导入 [工作流 YAML](w2/dify/feedback_workflow_v1.0.yml)，换成已配置的模型凭据；HTTP 调用 `/workflows/run` |
| 飞书多维表格 | `W3_BITABLE_MODE=feishu`、`FEISHU_APP_ID`、`FEISHU_APP_SECRET`、`FEISHU_BITABLE_APP_TOKEN`、`FEISHU_BITABLE_TABLE_ID` | 建 28 个字段（见 [feishu_schema.json](w3/feishu_schema.json)），给自建应用多维表格读写权限并把应用加入文档协作者 |
| 飞书群提醒 | `W3_WEBHOOK_MODE=feishu`、`FEISHU_WEBHOOK_URL`、可选 `FEISHU_WEBHOOK_SECRET` | 自定义机器人；开启关键词或签名校验时按群规则配置 |
| 定时提醒 | `python w3/scripts/register_windows_tasks.ps1 -DryRun` → 正式注册 | 两个任务：`09:30`、`17:30`；脚本只调用 `remind`，只推送未处理项 |

真实联调记录：[单条 smoke](w3/artifacts/20_feishu_smoke.json) → [120 条真实 Dify 评测运行](w3/artifacts/22_feishu_eval_120.json) → [提醒 dry-run](w3/artifacts/30_remind_dryrun.json) → [真实提醒](w3/artifacts/31_remind_real.json) → [同 slot 去重](w3/artifacts/32_remind_repeat.json)。仓库内的证据 SQLite 另保留 2026-12-19 至 2026-12-29 的 **13 个提醒槽 × 120 条 = 1,560 条**提醒记录（来自用户之后持续运行的 Windows 计划任务），不是只有初次演示的两次。

**不要提交** `w3/.env`、应用凭据或任何真实反馈。仓库没有内置可用密钥，公开演示不需要密钥。

## 评测复现

```powershell
# 只读 W1 gold 与 evidence SQLite，重建 evaluation.json 和实测 xlsx
python -X utf8 w4/tools/build_w4_eval.py

# 仅 Windows：用本机 Excel 重新计算并缓存公式
powershell.exe -NoProfile -ExecutionPolicy Bypass -File w4/tools/recalc_w4_workbook.ps1

# 只读最终验收（113 checks）
python -X utf8 w4/tools/verify_w4.py
```

`build_w4_eval.py` 会覆盖 [W4_评测实测_v1.0.xlsx](<w4/results/W4_评测实测_v1.0.xlsx>)；如果已经在 [计时工作簿](w4/timing/W4_计时实验_纯人工_120.xlsx) 里手填过数据，先复制备份。`recalc_w4_workbook.ps1` 需要 Windows + Excel，其他环境可直接读仓库里已保存的缓存值。

关于数据： [05_模拟反馈数据集_v1.0.xlsx](<05_模拟反馈数据集_v1.0.xlsx>) 是查看用副本，[`tools/w1_data.py`](tools/w1_data.py) 是唯一定义源；[`tools/build_w1_xlsx.py`](tools/build_w1_xlsx.py) 可重建。评测不把 gold 喂给模型，DEV-20 不计入 120 条成绩。

## 已知限制与下一步

- **没有做真人计时**，不能把示例目标 42.1% 或省时 ≥40% 写成实测；[两份计时工作簿](w4/timing/W4_计时实验_纯人工_120.xlsx) 留空，等同一人、同题、AI 等待计入的对照实验。
- **v1.1 仅是同集规则回放**，不是泛化结果；4 条 EVAL 冲突（APP-021、CS-004、CS-011、SAL-020）需要第三份标准裁决后重标；DEV-20 的 SAL-D04 也暴露了相似冲突。prompt v1.1 只有[建议稿](w4/W4_prompt改动建议_v1.1.md)，未上线未评测。
- **合并/拆分只有前端原型和审计设计**，W3 后端尚无对应的组管理接口（校验用例 TC-10 仍为否）；原始计划中的 3–5 人访谈也没有执行。
- **AI 评测是小样本、单标注者**，类型 100% 只表示在这 120 条模拟反馈上和这份 gold 一致；不应当作生产准确率。
- **原型与真实后端分离**：HTML 原型只在内存里操作、AI 值为 gold 占位；Figma 版只有页面跳转；真实 Dify/飞书链路在 W3，不直接驱动原型界面。
- **不是生产系统**：没有账号体系、多租户、权限隔离、移动端、实时流或自动回复/自动退款。

下一步优先级：先补真人计时与冲突样本重标，再把 v1.1 规则转成独立标注规范验证；工程上补后端合并/拆分、真实用户访谈、把只读生产看板接到 W3 数据源。

## 进一步阅读

- [项目计划](01_项目计划.md) · [一页纸项目章程](02_项目章程一页纸.md) · [分类体系与字段字典](03_分类体系与字段字典.md) · [标注手册](04_标注手册.md)
- [W4 评测报告](<w4/W4_评测报告_v1.0.md>)：口径、混淆矩阵、分片、badcase、规则、重复实验限制与复现
- [W4 交付说明](w4/README.md)：评测包、计时实验材料、案例与文件地图
- [W3 交付说明](w3/README.md)：全链路、真实服务接入、Windows 调度与安全注意事项

## 许可证

仓库暂未附开源许可证（默认保留全部权利）。如果计划公开复用，请先由项目作者选择并添加合适的 `LICENSE`（如 MIT / Apache-2.0）；Dify、飞书、Figma 等名称与商标归各自权利人所有。
