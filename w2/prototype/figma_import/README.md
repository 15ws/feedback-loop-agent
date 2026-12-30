# Figma html.to.design 导入包（已用于搭建 Figma 可交互原型）

这组文件用于把 W2 的六屏 HTML 原型交给 Figma 的 html.to.design 插件；它是**导入素材和复现记录**，不是可替代原型的运行入口。真正可分享的是 Figma 文件中的「页面 2」。2026-12-30 已用本地插件修复原型跳转并获用户点击确认，现在可演示六屏之间的原生 Figma 导航；Figma 版只有页面跳转，不含 HTML 原型的筛选、表单等动态交互，完整交互演示仍用 [../index.html](../index.html)。

## 已生成的文件

- `01_dashboard.html` … `06_settings.html`：六条路由经 Chrome 预渲染后的静态页面；CSS 已内联、脚本已移除、屏幕间的 `href` 已改写为同目录文件名。
- `../FeedbackLoop_HTMLtoDesign_import.zip`：六页打包，供 html.to.design 的 File 页签上传。
- 生成脚本：`../../../tools/build_figma_import.py`。

## 已完成的导入

- Figma 文件：作者工作区里的设计文件「页面 2」（这是个人草稿中的链接式原型；仓库只收录可复现的 HTML、插件源码和操作记录，不包含原文件 URL 或 `.fig` 副本）
- 2026-12-29 23:40 使用 html.to.design FREE 版导入 zip；画布里出现 6 个顶层 frame：`01_dashboard.html`、`02_inbox.html`、`03_detail_APP-003.html`、`04_groups_G02.html`、`05_exceptions.html`、`06_settings.html`。内容是可编辑层（不是单纯截图）。
- 导入时选择：Use Autolayout、Add hyperlinks、HTML layer names 均开启；其余默认关闭。插件提示本次后剩 2 次免费导入。

## 从问题到解决：站内原型跳转

1. 最初在 Figma 原型的 Prototype 页签可看到蓝色连接，但选中链接层显示 `Click → 127.0.0.1:…`；实际点击“反馈列表”会打开 `127.0.0.1:42921/02_inbox.html` 并连接失败。这是 html.to.design 的 Add hyperlinks 留下的外部 URL action，不是跳到 `02_inbox.html` frame 的原生交互。
2. 曾尝试关闭 Add hyperlinks 再导入，但 `html.to.design` 的其它导入行为/免费限制使问题没有稳定解决；Web 版 Figma 也不能加载本地开发插件。
3. **最终解决（2026-12-30）**：在 Figma Desktop 运行本地的 [figma_link_fixer](../figma_link_fixer/README.md) 插件，把跨页 URL action 改为 `NODE → NAVIGATE`、删除“跳自身”的 URL action，并清除 `Add hyperlinks` 同时设置在文本字符范围上的 Figma text hyperlink；用户实际点击确认六屏之间可在同一个 Figma 原型内跳转，悬停不再出现 `127.0.0.1`。
4. **当前状态**：Figma 文件「页面 2」是已验证可用的六屏链接式原型（可编辑图层）。它不是全功能 HTML demo：筛选/搜索、复核保存、移组/合并/拆分、toast 与审计等 JS 动态交互请用 `../index.html`。如果还要继续编辑设计，不要再用 html.to.design 覆盖这六屏；需要重跑链接修复时按插件 README 操作。

## 依据

- html.to.design 的 Import options 文档对 Add hyperlinks 的定义是“creates a Figma hyperlink for each link on the page”；对 Import link(s) 的说明是导入页面间的链接会成为 prototype interactions。见 https://html.to.design/docs/import-options/ 。
- Figma Plugin API 的文本范围超链接：`getStyledTextSegments(['hyperlink'])`、`getRangeHyperlink`、`setRangeHyperlink(start, end, null)`。见 https://developers.figma.com/docs/plugins/api/node-properties/ 。
