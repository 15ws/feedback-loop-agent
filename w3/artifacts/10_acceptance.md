# W3 验收记录（离线全链）

- 验收日期：2026-12-18
- 演示时钟：2026-12-19（固定，Asia/Shanghai）；审计存储为 UTC
- 模式：`W3_DIFY_MODE=stub`、`W3_BITABLE_MODE=sim`、`W3_WEBHOOK_MODE=capture`
- 数据：`05_模拟反馈数据集_v1.0.xlsx` 的 **eval 120 条**（dev 20 条未进入演示）

## 1. 结论

**本地离线全链通过**：读取 → 占位模型输出 → Python 独立校验 → SQLite → 模拟飞书多维表格 → 09:30 提醒留档。

**未验证**：真实 Dify API、真实飞书多维表格、飞书群机器人发消息、Windows 计划任务已注册。因为本机没有相应凭据，且本次没有注册系统调度任务；相关适配器和注册脚本已有单测/`-DryRun` 检查。真实效果和 W4 指标仍为空。

## 2. 可复现证据

| 证据 | 位置 | 关键值 |
|---|---|---|
| 第一次 run | `01_run_eval_first.json` | 120 processed/accepted；inserted 120；failed 0；bitable created 120 |
| 第二次同数据 run | `02_run_eval_second.json` | 120 accepted、120 unchanged；bitable created 0 / updated 0 / unchanged 120 / failed 0 |
| 确认 APP-003 | `03_review_confirm_APP-003.json` | review `已确认`；无字段变更；bitable updated 1 |
| 修改 APP-004 | `04_review_change_APP-004.json` | `final_refund_risk` 中→高；review `已修改`；bitable updated 1 |
| 进展 APP-001 | `05_process_APP-001.json` | 处理中；assignee 产品-小林（演示）；bitable updated 1 |
| 进展 APP-002 | `06_process_APP-002.json` | 已处理；assignee 产品-小林（演示）；bitable updated 1 |
| 09:30 提醒 | `07_remind_0930.json` / `07_remind_0930_message.txt` | slot 2026-12-19 09:30；候选 119（待处理 118、处理中 1）；高风险 22；sent true |
| 同一 slot 重复提醒 | `08_remind_0930_repeat.json` | 候选 0；sent false |
| 最终状态 | `09_status_after_demo.json` | 120 条；已确认 99 / 已修改 1 / 待复核 20；处理中 1 / 已处理 1 / 待处理 118；低 79 / 中 19 / 高 22；open exceptions 0 |
| 全量单测 | `11_pytest.txt` | `16 passed in 2.71s`（exit 0） |

## 3. SQLite 交叉核对（演示后）

- `PRAGMA integrity_check` → `ok`
- 表存在：`audit_log, exceptions, feedback, group_history, groups, reminders, runs, sqlite_sequence`
- 行数：feedback 120、exceptions 0、audit_log 6、group_history 0、runs 2、reminders 119、groups 31
- 两次重放后 `SELECT DISTINCT run_id FROM feedback` 只有 `RUN-20261219-010000-5400`（没有因纯重放刷新 run_id/updated_at）
- 提醒 slot_key：`2026-12-19T01:30:00Z`；非空 `last_reminded_at` 的反馈 119 条
- APP-001：`process_status=处理中`、assignee=产品-小林（演示）、`last_reminded_at=2026-12-19T01:30:05Z`
- APP-002：`process_status=已处理`、assignee=产品-小林（演示）、`last_reminded_at=NULL`（已处理因此不在 09:30 提醒内）
- APP-004：
  - `ai_refund_risk=中`、`final_refund_risk=高`、`review_status=已修改`
  - reviewer=产品实习生（演示）、reviewed_at=`2026-12-19T01:16:00Z`
  - correction_reason=`优惠券失效导致多付30元，按直接资金损失上调为高风险，请客服优先核实`
  - audit_log：`manual_edit`，field_name=`final_refund_risk`，old=`中`，new=`高`，reason 同上
- APP-003 audit_log：`review_confirmed`，field_name=`review_status`，old=`待复核`，new=`已确认`，01:15Z
- 人工改风险后 `final_refund_risk=高` 为 22 条（原始 gold 21 + APP-004 上调 1）

## 4. 模拟多维表格交叉核对

`w3/runtime/sim_feishu_bitable.json`：`seq=120`、`len(records)=120`。

- APP-004 行：`ai_refund_risk=中`、`final_refund_risk=高`、`review_status=已修改`、`correction_reason` 与 reviewer/time 均已写回
- APP-003 行：`review_status=已确认`，reviewer/time 已写回
- 行数没有因第二次相同 run 增加（120 → 120），对应第二次报告 created 0 / updated 0 / unchanged 120

## 5. 单测覆盖（16 个）

`test_stub_pipeline_120_and_idempotent`（含二跑 bitable 不更新断言）、`test_validate_ai_gate`、`test_invalid_group_goes_to_queue_and_recovers`、`test_unassigned_stays_out_of_bitable_then_review_resolves`、`test_malformed_output_retries_then_queue_then_recover`、`test_manual_review_audit_and_confirm`、`test_ai_refresh_does_not_overwrite_human_final`、`test_process_update_and_two_slot_reminders`、`test_write_retries_then_exception_then_recover`、`test_dify_client_request_shape_and_errors`、`test_feishu_backend_request_shape`、`test_webhook_notifier_payload_and_failure`、`test_same_ai_with_source_change_refreshes_contact_fields` 等均通过；见 `11_pytest.txt`。测试不访问外网。

## 6. 调度脚本检查

已执行：

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\w3\scripts\register_windows_tasks.ps1 -DryRun
```

输出两条计划任务（`FeedbackLoop-W3-0930`、`FeedbackLoop-W3-1730`），均指向 `run_w3.ps1 remind`。**未执行**不带 `-DryRun` 的真实注册。

## 7. 验收边界

- `stub-gold-oracle` 把 W1 gold 当模拟模型输出；**不是真实 AI 结果，不能作为 AI 准确率或省时依据**。
- 没有配置/验证真实 Dify、真实飞书表格或群机器人发送；`w3/README.md` 的「接真实服务」需要凭据后做一次 1 条冒烟。
- 没有做真实 W4 的 120 条模型评测与计时实验；`06_评测记录模板_v1.0.xlsx` 仍待填真实输出。
