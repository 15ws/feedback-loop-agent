# W3 ｜ Dify → 校验 → 飞书多维表格 → 每日提醒

> Feedback Loop Agent · W3 交付包 v1.0 · 2026-12-18 · 全部使用 W1 虚构模拟数据。
> 一句话：把「读反馈 → 校验 → 幂等写表 → 09:30 / 17:30 提醒未处理」做成一条**可离线复现、失败可查、人工修改可追溯**的 Python 流水线。

> **后续状态（2026-12-19）**：W3 离线交付后，用户已按本页步骤接入真实 Dify v1.0、飞书多维表格、飞书群机器人与 Windows 计划任务并确认跑通（120 条真实推理并写入多维表格；证据见 `artifacts/20_feishu_smoke.json`、`22_feishu_eval_120.json`、`30`–`32`，数据库 `runtime/feedback_ops_prod.sqlite3`）。下面“没在真实 Dify/飞书运行过 / 未注册任务”等是 **W3 交付时点的离线状态**；真实评测与规则回放见 [../w4/W4_评测报告_v1.0.md](../w4/W4_评测报告_v1.0.md)。真人计时实验仍未执行，不得写省时数字。

## 先看最重要的边界

- **已跑通的是本地离线全链**：`stub-gold-oracle → Python 校验 → SQLite → 模拟飞书多维表格 → 提醒留档`。
- **没有在真实 Dify / 飞书里运行过**：本机没有 Dify、飞书应用凭据，也没有注册 Windows 计划任务。真实 API 适配器和调度脚本已经写好，并用伪 HTTP 测试覆盖；上线前仍需要你按本文「接真实服务」逐项验证。
- **`stub-gold-oracle` 不是模型**：它把 W1 的 gold 当模拟 AI 输出，只验证链路与幂等，不能用来计算准确率或省时。**当前没有任何实测 AI 准确率**；W4 再用真实模型输出（`06` 模板）评测。
- 演示时钟固定在 **2026-12-19**（不是电脑当前时间）；时间入参无时区时按 `+08:00` 理解，审计存储统一 UTC。
- 提醒已投递到**本地 JSONL**，未真的发飞书群消息；Windows 任务脚本只做了 `-DryRun`，未注册任务。

## 一图看懂 W3

```text
05_模拟反馈数据集_v1.0.xlsx（W1 gold 的 120 eval + 20 dev）
        │ load_dataset_items：评测只取 eval（默认）
        ▼
stub-gold-oracle ／ DifyAPIClient（真实 Dify workflow）
        │ validate_ai_output：8 个必填字段、枚举、有效组号、复核闸门
        │ 失败 → exceptions（model_error / validation / invalid_group / unassigned ...），不进结果
        ▼
SQLite（w3/runtime/feedback_ops.sqlite3）
   • ai_*（模型原值，永不被人覆盖） vs final_*（人工终值）
   • review_status：待复核 → 已确认 / 已修改
   • audit_log / group_history / exceptions / runs / reminders
        │ sync_to_bitable：按 feedback_uid upsert；未分配团队的不写表
        ▼
模拟多维表格 JSON ／ 飞书多维表格（28 个文本字段）
        │ remind_due：09:30 与 17:30 两个 slot，只提醒未处理/处理中
        ▼
本地 JSONL 留档 ／ 飞书自定义机器人 webhook
```

## 目录与文件

| 路径 | 作用 |
|---|---|
| `w3/feedback_ops/config.py` | 读 `w3/.env`（系统环境变量优先）、模式与路径配置 |
| `w3/feedback_ops/taxonomy.py` | 从 W1 数据源读取分类、枚举、31 组字典；只读不复制 |
| `w3/feedback_ops/store.py` | SQLite 规范状态：AI/人工双字段、审计、异常、运行记录、提醒 |
| `w3/feedback_ops/dify_client.py` | 真实 Dify API 客户端；`StubDifyOracle`（离线占位，明确标为非模型） |
| `w3/feedback_ops/pipeline.py` | 读取、独立校验、幂等运行、人工复核、进展更新、写表 |
| `w3/feedback_ops/bitable.py` | 模拟多维表格（JSON）+ 真实飞书写回客户端（tenant_access_token、分页、create/update） |
| `w3/feedback_ops/reminders.py` | 09:30 / 17:30 未处理提醒；本地留档 / 飞书 webhook + 签名 |
| `w3/feedback_ops/timeutil.py` | ISO 时间解析（naive = Asia/Shanghai）与 UTC 存储 |
| `w3/feedback_ops/cli.py` | `init / run / review / update-process / remind / status` |
| `w3/scripts/run_w3.ps1` | PowerShell 启动器（默认用 PATH 里的 `python`，可用 `W3_PYTHON` 覆盖） |
| `w3/scripts/register_windows_tasks.ps1` | 注册每日 09:30 / 17:30 的计划任务（默认需加 `-DryRun` 才只预览） |
| `w3/.env.example` | 全部配置项与默认离线值；复制为 `w3/.env` 使用 |
| `w3/feishu_schema.json` | 28 个字段的建表清单（不是飞书建表 API 导入格式） |
| `w3/tests/test_feedback_ops.py` | 16 个测试：幂等、校验、复核审计、提醒、重试、真实适配器伪 HTTP 等 |
| `w3/artifacts/` | 本次离线演示的 JSON 结果、提醒文本、pytest 输出、验收记录 |
| `w3/runtime/` | 演示后的 SQLite、模拟表 JSON、提醒留档（可再生，不入库） |

## 已完成的离线演示（结果是真的，数字不是模型分）

演示是 `W3_DIFY_MODE=stub` + `W3_BITABLE_MODE=sim` + `W3_WEBHOOK_MODE=capture`，分别保留在 `w3/artifacts/01`–`09`：

| 步骤 | 结果 | 证据 |
|---|---|---|
| 2026-12-19 09:00 第一次跑 eval | 120 条 accepted / inserted；写表 created 120、failed 0 | `01_run_eval_first.json` |
| 同一 120 条再跑一次 | 120 unchanged；bitable created 0 / updated 0 / unchanged 120；`run_id` 不变 | `02_run_eval_second.json` |
| 复核确认 APP-003 | 状态 `已确认`；无人为字段变更；写表 updated 1 | `03_review_confirm_APP-003.json` |
| 人工把 APP-004 退款风险 中→高 | 状态 `已修改`；最终值变为高风险；AI 原值仍为「中」；审计留 old/new/原因 | `04_review_change_APP-004.json` |
| APP-001 更新进展 | `处理中`，负责人「产品-小林（演示）」；写表 updated 1 | `05_process_APP-001.json` |
| APP-002 更新进展 | `已处理`，负责人「产品-小林（演示）」；写表 updated 1 | `06_process_APP-002.json` |
| 09:30 提醒 | slot 2026-12-19 09:30；候选 119（待处理 118 + 处理中 1），其中高风险 22；消息列出高风险前 8 条，其余看表 | `07_remind_0930.json`、`07_remind_0930_message.txt` |
| 同一 slot 再提醒 | 候选 0、sent false（不重复@） | `08_remind_0930_repeat.json` |
| 最终 status | 120 条；已确认 99 / 已修改 1 / 待复核 20；处理中 1 / 已处理 1 / 待处理 118；低 79 / 中 19 / 高 22；open exceptions 0 | `09_status_after_demo.json` |

> APP-004 已改高，所以演示后高风险从 21 变 22；这是人工修正后的值，不是模型判断。其余原始 gold 不变。
>
> 演示默认读取 eval 120 条；`dev` 20 条没有进入本次演示结果。提醒候选 119 = 120 − 已处理 1（APP-002）。同一 slot 的 119 条已留档，因此再提醒为 0；下一个 slot 若仍未处理，仍会再次提醒。

更细的验收断言与 SQLite/模拟表交叉核对见 `w3/artifacts/10_acceptance.md`。

## 快速开始

```powershell
# 在仓库根目录执行

# 1) 查看当前演示状态（无需联网）
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\w3\scripts\run_w3.ps1 status

# 2) 离线演示一次（默认 stub + sim + capture；已有数据时为幂等重放）
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\w3\scripts\run_w3.ps1 run --dataset eval --report w3\artifacts\run_again.json

# 3) 重跑单元测试
python -X utf8 -m pytest w3\tests -q -p no:cacheprovider
```

Windows PowerShell 5.1 默认执行策略可能会拦截 `.\w3\scripts\run_w3.ps1` 的直接调用，所以上面用 `powershell.exe -ExecutionPolicy Bypass -File` 显式调用；脚本里有中文，保存为 UTF-8 with BOM。若 PATH 里的 `python` 不是 Python 3.10+，用 `W3_PYTHON` 指向你的 Python 解释器。

> 想从空白复现：先备份/删除 `w3/runtime` 和 `w3/artifacts`，`run_w3.ps1 init` 会重建库并 seed 31 个组；再按 `10_acceptance.md` 的步骤重跑。不要删除 `w3/artifacts` 里的验收记录，除非你准备重新生成。

常用子命令（`--now` 可注入演示时间；不传则用当前时间）：

```powershell
run_w3.ps1 init
run_w3.ps1 run --dataset eval --now 2026-12-19T09:00:00+08:00 --report w3\artifacts\01_run_eval_first.json
run_w3.ps1 run --dataset eval --now 2026-12-19T09:02:00+08:00 --report w3\artifacts\02_run_eval_second.json
run_w3.ps1 review --uid APP-003 --reviewer "产品实习生（演示）" --reason "已核对原始反馈，问题类型、风险、团队和问题组无误" --now 2026-12-19T09:15:00+08:00 --report w3\artifacts\03_review_confirm_APP-003.json
run_w3.ps1 review --uid APP-004 --reviewer "产品实习生（演示）" --refund-risk 高 --reason "优惠券失效导致多付30元，按直接资金损失上调为高风险，请客服优先核实" --now 2026-12-19T09:16:00+08:00 --report w3\artifacts\04_review_change_APP-004.json
run_w3.ps1 update-process --uid APP-001 --process-status 处理中 --assignee "产品-小林（演示）" --operator "产品实习生（演示）" --now 2026-12-19T09:20:00+08:00 --report w3\artifacts\05_process_APP-001.json
run_w3.ps1 update-process --uid APP-002 --process-status 已处理 --assignee "产品-小林（演示）" --operator "产品实习生（演示）" --now 2026-12-19T09:25:00+08:00 --report w3\artifacts\06_process_APP-002.json
run_w3.ps1 remind --slot 2026-12-19T09:30:00+08:00 --now 2026-12-19T09:30:05+08:00 --report w3\artifacts\07_remind_0930.json --message-out w3\artifacts\07_remind_0930_message.txt
run_w3.ps1 remind --slot 2026-12-19T09:30:00+08:00 --now 2026-12-19T09:31:00+08:00 --report w3\artifacts\08_remind_0930_repeat.json
run_w3.ps1 status --report w3\artifacts\09_status_after_demo.json
```

## 规则与保证

- **一次写入前四道校验**：JSON 可解析 / Dify parser 的 `parse_status=ok` → 8 个必填字段与枚举 → 有效且启用的组号（G99 等无效会进异常）→ 独立复核闸门（高风险、置信度 < 0.70、owner 待确认、证据 quote 不在原文、组的主类型/主团队不一致）。任一不通过：失败项进异常队列，**不进入结果也不写表**。
- **AI 原值与人工终值分列**：`ai_*` 永远不会被 review 覆盖；人工改的是 `final_*`，并有 `reviewer / reviewed_at / correction_reason` 与 `audit_log`（operator、field_name、old/new、reason）。
- **幂等**：`feedback_uid` 是 upsert 键，重复消息不加行；纯重放不更新 `updated_at`、不增加写表次数。相同 `feedback_uid` 的 AI 重跑若与旧 AI 相同则真 no-op；若 AI 有变化会产生 `ai_refreshed` 审计。人工改过的终值（`已修改` 或终值≠旧 AI）会**保留不动**并回到待复核；仅「已确认且终值=旧 AI」的普通记录会跟随新 AI 更新并回到待复核，等待人工再确认。源字段（渠道/时间/原文）变化会刷新联系字段但不改 AI/人工标签。
- **失败与重试**：Dify/模型调用与解析失败最多 3 次尝试（`--max-model-retries 2`）；写表失败按行重试 `--max-write-retries 2`（总 3 次），仍失败保留 `write_failed` 异常，下一次成功重试会自动关闭它。单行失败不阻断其他行。
- **提醒**：`remind` 找最近一个 09:30 / 17:30 边界（或 `--slot` 显式指定），只取 `process_status IN (待处理, 处理中)` 且 `last_reminded_at` 为空/早于该 slot 的记录；发送成功后写 `reminders` 和 `last_reminded_at`。同一 slot 重复执行不重复发；若在下个 slot 之前已处理，则不再提醒。`--dry-run` 不发送也不标记。
- **不写飞书的行**：`final_owner_team` 为空或 `待确认` 的反馈只在异常队列，不写表（`unassigned`）。

## 接真实服务（尚未线上验证）

复制并编辑配置：

```powershell
Copy-Item .\w3\.env.example .\w3\.env
notepad .\w3\.env
```

### 1. 真实 Dify

1. 把 `w2/dify/feedback_workflow_v1.0.yml` 导入 Dify（目标 1.18 / DSL 0.7.0），按 `w2/dify/README.md` 换成本机可用的模型 provider key，发布 workflow。W2 只做过 DSL 静态校验，**没有在 Dify 实例里导入过**。
2. 在 `w3/.env` 设 `W3_DIFY_MODE=api`、`DIFY_API_BASE`（带或不带 `/v1` 均可）与 `DIFY_API_KEY`。
3. 先跑 `run --limit 1` 验证 worklow 返回的 `data.status=succeeded` 且 `data.outputs` 含 `parse_status`、`result_json` 等；失败会进 `exceptions`，不会写表。

### 2. 真实飞书多维表格

1. 在飞书开放平台创建自建应用，给应用开通多维表格读写权限，并让应用能访问目标多维表格（按企业管理员要求发布/授权）。
2. 按 `w3/feishu_schema.json` 建表：28 个字段名需完全一致，建议全部建为文本；主字段/第一列命名为 `feedback_uid`。这份 JSON 是字段清单，不是可直接导入的 API schema。
3. 设置 `W3_BITABLE_MODE=feishu` 及 `FEISHU_APP_ID / FEISHU_APP_SECRET / FEISHU_BITABLE_APP_TOKEN / FEISHU_BITABLE_TABLE_ID`。如果是从离线演示切到真实表，建议同时把 `W3_DB_PATH` 指到新库，避免演示数据混入真实表。
4. 首次 `run` 或 `review` 会加载远端表并按 `feedback_uid` 匹配已有记录；只做 create/update，不会重复建。

### 3. 真实提醒

- 飞书群添加「自定义机器人」，设 `W3_WEBHOOK_MODE=feishu`、`FEISHU_WEBHOOK_URL`；若机器人启用了签名校验，填 `FEISHU_WEBHOOK_SECRET`（否则留空）。
- 不改配置时，默认写本地 `w3/runtime/reminders_capture.jsonl`，不发送任何外网请求。

### 4. 每日 09:30 / 17:30 调度

```powershell
# 只预览（已执行过）
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\w3\scripts\register_windows_tasks.ps1 -DryRun
# 真正确认后再去掉 -DryRun 注册（本次未执行）
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\w3\scripts\register_windows_tasks.ps1
```

注册后会创建 `FeedbackLoop-W3-0930` 和 `FeedbackLoop-W3-1730` 两个任务，调用 `run_w3.ps1 remind`。脚本不指定 `--now/--slot`，运行时会找最近边界；请先确认 Windows 系统本地时区是北京时间（或把脚本触发时间改成你的本地 09:30 / 17:30），再手动 `remind --dry-run` 验收。

## 测试与验证

```powershell
python -X utf8 -m pytest w3\tests -q -p no:cacheprovider
# 16 passed in 2.71s
```

覆盖点：数据契约（120 条 gold 与 31 组一致）、校验闸门、120 条 stub 首跑与幂等重放、无有效组/未分配/非法 JSON 重试、人工修改与确认审计、人工修正不被 AI 刷新覆盖、进展更新与双时段提醒、写表失败重试、Dify HTTP 客户端成功/错误、真实飞书多维表格伪 HTTP（token 缓存、分页、create/update）、webhook 签名与错误。也覆盖源字段变化时联系人字段刷新。测试全部用本地 SQLite/模拟表/伪 HTTP，不走到外网。

## 已知边界与下一步

- 尚未配置/验证真实 Dify、真实飞书表格、真实群机器人与 Windows 计划任务；需要按上面步骤填凭据后跑 1 条冒烟。
- 没有做并发锁或多进程安全；单机单人演示可用。SQLite WAL/并发不是 W3 目标。
- 没做真实模型效果评测；`stub-gold-oracle` 只能验证 plumbing。W4 跑 120 条真实输出后，把 `06_评测记录模板_v1.0.xlsx` 填起来，再决定是否调 prompt/规则。
- 没有做移动端、权限系统、复杂 RBAC、消息平台 OAuth；W1/W2 的范围边界仍有效。
- 仅支持当前 28 个字段清单；字段改名需要同步 `w3/feishu_schema.json`、`bitable.py` 和真实表，然后重新 `run` 核对。

## 变更记录

| 版本 | 日期 | 内容 |
|---|---|---|
| W3 v1.0 | 2026-12-18 | 离线全链跑通 + SQLite 审计 + 模拟飞书表 + 提醒留档 + 16 tests + 真实适配器（未线上验证） |
