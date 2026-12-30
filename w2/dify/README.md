# Dify 工作流 v1.0｜导入与交接

> 目标：把**一条**反馈变成结构化建议（问题类型 / 退款风险 / 责任团队 / 问题组 / 置信度 / 原文证据 / 是否需人工复核）。
> 当前只是 **v1.0 可导入候选**：静态 DSL 校验与本地逻辑自测已过，**未在真实 Dify 实例中导入或调用模型**。

## 文件

| 文件 | 用途 |
|---|---|
| `feedback_workflow_v1.0.yml` | Dify DSL 0.7.0，5 节点线性工作流（按 Dify 1.18 的目标 schema 对齐） |
| `prompts/system_v1.0.md` | LLM 系统提示词：7 类型 / 3 档风险 / 5 团队路由 / 31 组字典 / 输出契约 / 4 条 dev few-shot |
| `prompts/user_v1.0.md` | 用户提示词：绑定 start.channel / start.feedback_uid / normalize.clean_text |
| `ai_output_schema_v1.0.json` | 模型应输出 JSON 的 Draft 2020-12 Schema（供提示词/测试/后续校验共用） |
| `code/normalize_input_v1.py` | 节点 01：清洗原文 + 输入校验（四渠道、UID 非空、文本 1–5000 字） |
| `code/parse_validate_v1.py` | 节点 03：JSON 解析 + Schema 校验 + 证据核验 + 人工复核闸门 |

## 导入步骤（Dify 1.18 / DSL 0.7.0）

1. 在 Dify 的 Studio → 导入 DSL 文件，选择 `feedback_workflow_v1.0.yml`。若实例版本更旧/更新，先看导入报错；必要时从同版本新建工作流导出 YAML 对照升级。
2. 导入后确认模型供应商插件可用：本文件 dependency 固定为 `langgenius/openai:0.2.6@e2665624a156f52160927bceac9e169bd7e5ae6b936ae82575e14c90af390e6e`，LLM 节点指向 `langgenius/openai/openai` 的 `gpt-4.1-mini`（来自官方 1.18 DSL 样例）。**请在该供应商里配置自己的 API key**，或把 LLM 节点改成你已配置的模型；换模型不改变节点结构，但未用其他模型实测过这份提示词。
3. Start 节点需要三个输入：`feedback_uid`（文本）、`channel`（下拉：应用商店评论 / 客服工单 / 社群问卷 / 销售/客户成功）、`raw_text`（段落，最大 5000）。`feedback_uid` 用 W1 的 `APP-001` 这类值即可。
4. 先用开发集或 1 条样例跑通：例如 APP-003「付款成功两次，订单却显示未支付，钱到底去哪了？」应得到「支付与退款 / 高 / 客服 / G02」方向的建议；再检查 `needs_human_review` 与 `review_reasons`。**不要**把开发集小抄当成绩，也不要把 prompt 里的 gold 当模型输出。
5. 跑通后再把 120 条评测（gold 在 `tools/w1_data.py`，勿被模型看到）逐条写入你的评测模板 J–M 列。模型原始输出与 `parse_status` 建议另存 JSONL 一份；W3 Python 才做写飞书。

> 没有在本地 Dify 安装环境下验证导入，故没有「已导入成功」截图或真实模型结果；本文件刻意不写准确率。

## 节点与数据流

```
start ─(feedback_uid, channel, raw_text)─▶ normalize ─(clean_text, input_ok, input_issue)─▶ classify (LLM) ─(text)─▶ parse_validate ─▶ end
01 输入清洗与校验                       02 语义分类与建议                          03 解析/校验/人工复核闸门         12 个输出字段
```

- `normalize`：去除首尾空白、BOM；空 UID / 非四渠道 / 空文本 → `input_ok=false` 并带 `input_issue`（节点继续走，由后续解析失败转为复核，不裸写）。
- `classify`：temperature 0.1，system prompt 要求只输出严格 JSON 对象（不输出 Markdown 代码围栏）；包含 31 个合法组号与 4 条 dev 示例。
- `parse_validate`：只接受 8 个键，全部必须；非法/缺失/额外键 → `schema_error`；坏 JSON → `invalid_json`；空输入 → `invalid_input`；合法输出 → `parse_status=ok` 并计算最终 `needs_human_review`。
- `end`：返回 `result_json`、`parse_status`、建议字段、`group_title`、`confidence`、`needs_human_review`、`evidence_verified`、`review_reasons`、`validation_errors`。

## 必须记住的人工复核闸门

`needs_human_review=true` 只要满足任一：模型自报需要复核 / `refund_risk=高`（固定加「高风险退款必须先人工复核」）/ `owner_team=待确认` / `confidence < 0.70` / `evidence_quote` 在原文中核验不到（去掉空白差异后比对）/ 组号主类型与 `problem_type` 不一致 / 组主责与 `owner_team` 不一致。

失败时不会假装成功：返回 `parse_status` 为 `invalid_input`、`invalid_json` 或 `schema_error`，`needs_human_review=true`，并带 `validation_errors`；`result_json` 只有错误上下文，不进入飞书写回。重试与异常队列在 W3 Python 实现（计划 ≤2 次），Dify 单节点解析本身不替你重试。

## 已知边界与接续

- 这是一条单条工作流（v1.0 的验收口径是「单条稳定」），不是批量任务；批量、去重、飞书写入、权限、调度都在 W3。
- Dify LLM 节点的输出 schema 兼容性最终以你实际导入的 Dify 版本为准；静态校验不等于真实运行。
- 31 组字典、7 类型、风险/owner 定义来自 `../../03_分类体系与字段字典.md` 与 `../../tools/w1_data.py`。改口径时先改数据源，再重跑生成器：
  ```powershell
  python -X utf8 tools/build_w2_dify.py
  python -X utf8 tools/test_w2_dify.py
  ```
  `feedback_workflow_v1.0.yml` 和代码节点是生成的；不要手改生成文件后不更新 builder。
- 验证记录：DSL 0.7.0 `--dify-version 1.18 --strict` 通过；`test_w2_dify.py` 59 checks 通过（含 `evidence` 核验、高退款强制复核、坏 JSON/未知组号/额外字段/非法置信度等）。没有真实 Dify API 执行。清理临时参考仓库后，validator 那一项会显示 SKIP，其余 58 checks 仍全部通过。

## 自测命令

```powershell
python -X utf8 tools/test_w2_dify.py
```
