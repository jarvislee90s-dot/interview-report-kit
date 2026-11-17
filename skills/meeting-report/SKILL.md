---
name: meeting-report
description: "基于润色后的会议实录生成组件密集版的纪要和总结 HTML。支持组件编排（按触发条件选用）、时间轴隐去、多版本产出。输入为《会议实录（修正）.md》（来自 transcript-kit 技能）。"
---

# meeting-report · 纪要总结

## 定位

将润色后的会议实录转化为组件密集版的纪要和总结 HTML。核心工作：组件编排（按 AGENTS.md 触发条件选用可视化组件）→ 渲染 → 目检交付。

## 触发条件

- 用户提供《会议实录（修正）.md》或口述"帮我做会议纪要和总结"
- 前置：transcript-kit 技能已产出实录修正稿

## 输入

| 输入 | 来源 | 说明 |
|---|---|---|
| 会议实录（修正）.md | transcript-kit 技能 | 润色后的实录，已去时间轴 |
| 用户偏好（可选） | 口头/文字 | 组件密度、脱敏范围、定稿版本 |

## 工作流

### ⑥′ 组件选用（可选）

按 AGENTS.md §2.1 触发条件通读实录，识别可可视化段落（对比→表格、顺序→步骤条、量级→数字卡、二维→象限图等），改写为组件块。无合适场景跳过。

### 渲染

```bash
python scripts/render.py 会议实录（修正）.md --template clean-doc/minutes --out 访谈纪要.html
python scripts/render.py 会议总结.md --template clean-doc/summary --mindmap 思维导图.png --out 会议总结.html
```

### 目检

浏览器打开双 HTML，确认：章节完整、组件配对正确、无时间戳残留（如已要求隐去）、无排版溢出。

## 输出

| 文件 | 说明 |
|---|---|
| 访谈纪要.html | 润色稿按章节排列，无时间轴 |
| 会议总结.html | 组件密集版总结，含总导图 |
| 会议总结.md / 会议实录（修正）.md | 可编辑的事实源 |

## 踩坑要点

- 图片 max-height 与 width:100% 并用时需加 object-fit:contain 防压扁
- meta 区必须在 `---` 分隔线之前，否则会以引用块重复渲染进正文
- CRLF 输入需容错（Windows 手编 md 常见）
- bold 行过滤条件不可过宽（粗体开头的正文段落≠发言人行）

## 依赖

- transcript-kit 技能产出实录修正稿
- render.py 渲染引擎（含组件体系 + IF 条件块）
- clean-doc 等 summary/minutes 模板
