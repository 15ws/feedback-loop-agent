# W2 交付说明｜回响 FeedbackLoop v1.0

> 2026-12-18 · 承接 W1 · 本阶段目标：6 个核心界面 + Dify 工作流 v1
> 所有数据均为 W1 的 120 条模拟反馈；本阶段的数字是界面演示状态，**不是实际模型准确率或省时结果**。

> **后续状态（2026-12-19）**：W2 交付时“未在 Dify 在线导入/未调用真实模型”的限制已解除——工作流 v1 已导入真实 Dify，并在 W3 对 EVAL-120 做了 `dify-api` 推理（结果见 [../w4/W4_评测报告_v1.0.md](../w4/W4_评测报告_v1.0.md)）。**本页描述的 6 屏原型仍是静态演示**，AI 值为 W1 gold 占位、不读取生产库；下面的“未导入/占位”表述为 W2 当时的交付状态。真实服务联调和计时边界以根 README 与 W4 报告为准。

> **2026-12-30 补充**：六屏也已在 Figma Desktop 中通过 html.to.design 导入为可编辑层（页面 2），并用本地插件 `FeedbackLoop Figma Link Fixer` 修复了原型跳转。用户已点击确认可在同一个 Figma 原型内跨屏导航。它只有六屏与页面跳转，不含 HTML 版的筛选、复核表单、toast、审计等 JS 动态交互；两份原型都保留。使用/保存见 [prototype/figma_link_fixer/README.md](prototype/figma_link_fixer/README.md) 与 [prototype/figma_import/README.md](prototype/figma_import/README.md)。

## 1. 本阶段交付

| 交付物 | 位置 | 状态 |
|---|---|---|
| 可点击高保真原型（6 屏） | [prototype/index.html](prototype/index.html) | 已实现；Chrome/Edge 可直接打开，无需服务器 |
| 6 张 1440px 预览图 | [prototype/previews/](prototype/previews/) | 已从最终版重拍 |
| Dify 工作流 DSL v1.0 | [dify/feedback_workflow_v1.0.yml](dify/feedback_workflow_v1.0.yml) | 已生成；DSL 0.7.0 strict 校验通过；**未在 Dify 实例中导入** |
| Prompt / JSON Schema / 代码节点 | [dify/](dify/) | 已生成并自测；详见 `dify/README.md` |
| 生成与验证脚本 | [../tools/](../tools/) | `build_w2_prototype.py`、`build_w2_dify.py`、`test_w2_dify.py` |
| Figma 六屏可交互原型（链接式） | [prototype/figma_link_fixer/README.md](prototype/figma_link_fixer/README.md) · [prototype/figma_import/README.md](prototype/figma_import/README.md) | 已导入 Figma 页面 2；本地插件修复跳转，用户手动点击确认；2026-12-30 |

**与原始计划的一处偏差（需如实说明）**：原计划用 Axure 画 6 个界面。本机安装的 Axure RP 9 Team Edition 9.0.0.3746 启动后提示 “Your trial has ended. Please enter your license.”，无法新建文件；因此改为**自建 HTML/CSS/JS 可点击高保真原型**，保留相同的 6 个核心界面与交互目标。它不是 `.rp` 文件。若面试或团队需要 Axure 源文件，可对照预览图重绘，或在有授权许可证的机器上迁移；不要声称本交付含 Axure 源文件。

另外，W2 计划中的「3–5 个 15 分钟用户访谈」未执行（没有真实用户访问条件），属于后续可补项；本包不把模拟需求当成访谈结论。

## 2. 如何打开与演示

用 Chrome 或 Edge 打开 `prototype/index.html`。页面通过 `file://` 运行，不需要联网或启动服务；数据在 `data.js`，样式与交互在 `styles.css`、`app.js`。

**推荐 3 分钟演示路线**

1. **工作台**：120 条反馈 / 21 条待复核 / 21 条高风险 / 31 个问题组；7 类型分布与 4 渠道来源。
2. 点「进入待复核」→ 列表只剩 21 条；点第一条 **APP-003** 进入复核。
3. **反馈复核**：原文只读；AI 建议暂用 W1 gold 占位；把问题类型改为别的值 → 按钮变「保存修改」，不填修改原因会拦截；选合法问题组会同步主类型/主责。保存后状态变「已修改」，写入审计并可回看。
4. **问题组 G02**：勾选一条 → 「移组」到 G05 → 填原因确认；回 G02 可看到成员减少、审计有一条移组记录，G05 成员增加。还可试「合并到…」「拆分为新组」和「登记为正式组」。
5. **异常队列**：4 条演示异常（无效组号 / 未分配 / 模型格式错误 / 飞书写回失败）；可查看错误 JSON 与「系统怎么处理」。
6. **自动更新**：渠道开关、每日 09:30 / 17:30 提醒、强制规则与保存反馈。此处是配置预览，W3 才接真实飞书和定时任务。

**状态存储**：原型状态只在当前浏览器页面的内存里。刷新页面会回到演示初始状态；不会写飞书、不会调用 Dify、不会向任何服务器上传内容。初始状态按「高风险 = 待复核（21 条）、其余 = 已确认（99 条）、已修改 0 条」生成。

## 3. 六屏清单

| # | 界面 | 路由 / 文件 | 核心能力 |
|---|---|---|---|
| 1 | 工作台（总览） | `#/dashboard` · `previews/01_dashboard.png` | KPI、类型分布、渠道来源、优先处理、复核进度 |
| 2 | 反馈列表 | `#/inbox` · `previews/02_inbox.png` | 120 条、12 条/页、搜索 + 渠道/类型/风险/团队/状态筛选、排序 |
| 3 | 反馈复核 | `#/detail/APP-003` · `previews/03_detail_APP-003.png` | 原文不改写、AI 占位值、修改原因校验、高风险提示、审计、同组反馈 |
| 4 | 问题组工作台 | `#/groups/G02` · `previews/04_groups_G02.png` | 31 组目录、勾选、移组/合并/拆分、待登记组、变更记录 |
| 5 | 异常队列 | `#/exceptions` · `previews/05_exceptions.png` | 4 类演示异常、错误原因、系统处置；可标记处理或重新执行（演示） |
| 6 | 自动更新设置 | `#/settings` · `previews/06_settings.png` | 数据源开关、提醒时间、人工复核强制规则、保存/测试提醒（演示） |

> 路由从 `index.html` 后加 `#/...` 即可。交互只覆盖演示所需主流程，不是生产后台：没有登录、权限、真实数据库或多人并发。

## 4. 数据与 AI 占位口径

- 全部 120 条来自 `../05_模拟反馈数据集_v1.0.xlsx` 的「评测集_120」/ `../tools/w1_data.py` 的 `EVAL`，字段原样进入 `data.js`；另生成 4 条**明确的演示异常**，**不属于 120 条评测集**。
- 初始建议字段 = **W1 gold 标注占位**（「AI = W1 gold 占位」），用来演示界面与审核流程；**不是 Dify 推理输出，也不能据此谈准确率**。真正的模型输出接在 W3 的 Dify 返回上。
- 初始状态：高风险 21 条 → 待复核；其余 99 → 已确认。修改某人审核结论后：待复核 -1，已修改/已确认随之更新；改回初始值可显示「已确认」。
- 演示异常仅用于表达失败路径：无效组号 G99、待确认/未分配、缺 `refund_risk` 字段、飞书写回超时重试失败；它们不是实际 API 报错样本。

## 5. 验证记录

| 验证 | 方法 | 结果 |
|---|---|---|
| 六屏渲染 | headless Chrome 158 + CDP，逐路由取 H1/scrollWidth/截图 | 6 屏标题正确；1440px 下 scrollWidth = 1440，无横向溢出 |
| 高保真预览 | `previews/*.png`（1440×1050 浏览器视口，全页截图） | 已重拍；dashboard 1219 / inbox 1185 / detail 1347 / groups 1050 / exceptions 1103 / settings 1050 高 |
| 原型交互回归 | `../tools/test_w2_prototype.py`：headless Chrome 点击/输入，共 9 组：Dashboard、筛选搜索、复核校验与保存、移组、合并/拆分/登记、异常处理、设置、响应式 | 全部通过；交互期间 console/runtime errors 为空；1280/1024/480 宽 scrollWidth 等于视口 |
| Dify DSL 结构 | `$env:TEMP\dify-dsl-ref\scripts\validate_dsl.py --dify-version 1.18 --target-version 0.7.0 --strict` | **OK**，exit 0（共 5 节点 / 4 边） |
| Dify 自测 | `tools/test_w2_dify.py`（DSL 结构、prompt 字典完整、schema、代码节点 20+ 场景） | **59 checks PASS**（其中 1 项是本地参考 validator；清理临时参考仓库后单独跑会 SKIP 该项、显示 58 checks PASS） |
| Figma 原型跳转 | Figma Desktop `FeedbackLoop Figma Link Fixer`（替换 URL action → NODE NAVIGATE；删自链接；清 text hyperlink） | 用户 2026-12-30 实际点击确认：六屏内跳转成功，无 `127.0.0.1`；不是自动化测试 |

**未验证 / 不做承诺**：本机无 Dify 实例、无 LLM API key，未做「导入 Dify → 真实模型跑 120 条」；因此不能给出模型准确率、不能保证任意 Dify 版本导入零报错。`feedback_workflow_v1.0.yml` 的兼容性仅到达静态 schema 校验与官方样例结构对齐。导入与模型选择的接续步骤见 `dify/README.md`。

## 6. W3 接续点

- 用 `dify/` 工作流真实跑每个 `feedback_uid`，把返回的 `result_json` 作为 AI 原始值（另存，不覆盖 gold）。
- Python 负责幂等 `feedback_uid`、组号/枚举校验、人工修正留痕、写飞书多维表格、失败队列与 09:30 / 17:30 提醒。
- 把 6 屏原型里演示用的「AI 占位」和「内存状态」替换为真实后端；在此之前不把界面演示数字当评测结果。
