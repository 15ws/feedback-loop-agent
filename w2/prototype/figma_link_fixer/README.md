# FeedbackLoop · Figma 原型链接修复插件

> 2026-12-30 · 本地开发插件（未发布到 Figma Community）
> 已在本机 Figma Desktop 的「页面 2」上成功运行，用户手动点击确认六个导入页面可以在同一个 Figma 原型内跳转，不再打开 `127.0.0.1`。

## 解决什么问题

`html.to.design` 用 **Add hyperlinks** 导入六屏 HTML 时会留下两层外部链接：

1. **Prototype URL action**：`On click → https://127.0.0.1:42921/0X_*.html`；
2. **文本范围超链接**（text hyperlink）：链接文字上仍有悬停显示的本地 URL，即使右侧 Interactions 已经显示正确的 `Navigate to`，点击时仍会优先打开它。

本插件只修正 Figma 文档，不联网、不改 HTML/W3/飞书：

- 指向其他导入页的 URL action → 原生 `NODE / NAVIGATE`（SMART_ANIMATE 0.15s）；
- 指向当前页面自身的 URL action → 删除（Figma 不允许 frame 跳到自身；对应网页里的“点当前菜单”）；
- 六个导入 frame 内的**文字范围超链接** → 用 `setRangeHyperlink(start, end, null)` 清除；
- 不改已经是 `NODE` 的正确交互，可重复运行。

## 文件

| 文件 | 作用 |
|---|---|
| `manifest.json` | Figma 开发插件清单（`FeedbackLoop Figma Link Fixer`） |
| `code.js` | 扫描当前页六个顶层 frame，修复 reactions 并清除文本超链接 |
| `ui.html` | 显示 JSON 报告和关闭按钮 |

源码里 `TARGET_FILES` 固定匹配六个顶层 frame 名前缀：`01_dashboard.html`、`02_inbox.html`、`03_detail_APP-003.html`、`04_groups_G02.html`、`05_exceptions.html`、`06_settings.html`。**不要随意重命名这些顶层 frame**；若改名，须同步改 `TARGET_FILES`。插件只处理当前打开的页面（Page 2）。

## 以后怎么用

**本机已经导入过插件时：**

1. 在 **Figma Desktop**（Web 版不支持本地开发插件）打开文件，选中「页面 2」；
2. `Plugins → Development → FeedbackLoop Figma Link Fixer`；
3. 看白色插件的 JSON 报告；
4. 从 `01_dashboard.html...` 顶层 frame 点右上角 `▷`（头像与 Share 之间），再逐屏点导航测试。

**换电脑 / 换 Figma 账号：**

1. 复制整个 `figma_link_fixer` 文件夹到本机（三个文件需在同一目录）；
2. Figma Desktop → 左上角 Figma 图标 → `Plugins → Development → Import plugin from manifest...` → 选 `manifest.json`；
3. 再按上面步骤运行。

**什么时候需要重跑：**

- 只有当你再次用 `html.to.design` 重新导入/覆盖六屏，或手动留下了 `127.0.0.1` URL 交互时才需要。重新导入会增加副本、消耗免费导入次数；正常编辑和播放不必重跑。
- 重跑是安全的：已转成 `NODE` 的跨屏交互不变，已删的自链接不会重建；**已经手动删掉的交互，插件不会凭空补回**，需要手动加 `On click → Navigate to`。

## 报告字段（排查时看这个）

| 字段 | 含义 |
|---|---|
| `rootCount` | 找到的导入顶层 frame 数（应为 6） |
| `nodesWithReactions` | 有 Prototype 交互的节点数 |
| `urlActionsSeen` / `urlActionsReplaced` | 看到的旧 URL action 数 / 改成原生跳转的条数 |
| `selfUrlActionsRemoved` | 删掉多少条“跳自身”的旧链接 |
| `urlActionsUnmapped` / `unmappedSamples` | URL 里认不出六个文件名时出现（应看样本） |
| `textHyperlinksRemoved` / `textHyperlinkNodesCleared` | 清掉多少段 / 多少个文本层的文字超链接 |
| `textHyperlinkErrors` | 字体加载或文本超链接清理失败时的原因 |
| `errors` / `fatalError` | Prototype action 替换异常 / 插件级异常 |

判断成功：`errors`、`textHyperlinkErrors` 为空；原型里悬停侧栏不再出现 `http://127.0.0.1:42921/...`，来回点击始终留在同一 Figma 原型内。若没成功，先看 `urlActionsUnmapped`、`textHyperlinkErrors` 和 `errors`。

## 边界

- 修复的是**原型跳转**；Figma 版是六个静态可编辑 screen 的链接式原型，不包含 HTML 版里的筛选、复核表单、toast、审计等 JS 交互。完整交互演示仍用 [../index.html](../index.html)。
- 依赖 `html.to.design` 已导入好的 frame 和链接层。它不是通用插件，不适用于其他 Figma 文件。
- Figma 文件云保存；插件源码请与 W2 资产一起备份（见根 README 的保存建议）。

导入背景和最初遇到的问题见 [../figma_import/README.md](../figma_import/README.md)。
