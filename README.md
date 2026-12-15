<div align="center">

# interview-report-kit

**会议/访谈实录 → 让人想读完的 HTML 报告**（飞书妙记 · 腾讯会议 · 本地文档 · 本地录音多源输入）

一次真实访谈的原始录音转写，经过爬取、双源交叉校正、LLM 润色、结构化总结、思维导图，
最终一键套上任意一套模板，变成可以直接外发的单文件网页报告。

[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Tests](https://img.shields.io/badge/tests-145%20passed-brightgreen.svg)](tests/)

</div>

---

## ✨ 能力全景与样板效果

<div align="center">
<img src="docs/screenshots/capability-overview.png" width="920" alt="一图看懂：多源输入 → 参数开关 → 4×2 产物矩阵">
</div>

一次虚构路演访谈（1 小时 6 分 · 8 位发言人）跑完整条流水线的最终产出，`research-report` 版式、单文件 HTML：

| 📄 访谈纪要（53 个发言块 · 按发言人着色 · 可搜索） | 📄 会议总结（8 个主题章节 · 尾部内嵌思维导图） |
|:---:|:---:|
| <img src="docs/screenshots/demo-minutes.png" width="460"> | <img src="docs/screenshots/demo-summary.png" width="460"> |

完整产物与**多风格样板包**见 [examples/demo-interview/](examples/demo-interview/) 与 [examples/showcase-pack/](examples/showcase-pack/)。

---

## 🎨 八套模板，一键换装

同一次访谈的同一份 markdown，换一个 `--template` 参数就是另一种气质（另有 `meeting-report` 研究分享会套件，衍生自 `research-report`）：

| `dark-tech` 量化终端（暗黑仪表盘） | `editorial-press` 杂志社论（报刊专栏） |
|:---:|:---:|
| <img src="docs/screenshots/dark-tech-minutes.png" width="420"> | <img src="docs/screenshots/editorial-press-summary.png" width="420"> |
| 点阵暗纹 + 终端状态栏 + 左侧章节与发言频次边栏 | 温暖新闻纸底 + 双线刊头 + 首字下沉，深度专栏质感 |

| `research-report` 研报风（机构基准） | 总结版式（各 set 通用骨架） |
|:---:|:---:|
| <img src="docs/screenshots/research-report-minutes.png" width="420"> | <img src="docs/screenshots/research-report-summary.png" width="420"> |
| 藏青×鎏金、衬线标题、发言人彩色图例，机构外发首选 | 章节化总结 + 8 类可视化组件 + 内嵌思维导图 |

| `modern-card` Bento 网格 | `chat-bubble` 真实群聊 |
|:---:|:---:|
| <img src="docs/screenshots/modern-card-minutes.png" width="420"> | <img src="docs/screenshots/chat-bubble-minutes.png" width="420"> |
| Bento 便当盒题头 + 左侧悬浮章节目录，现代产品文档质感 | 桌面端 IM 群聊窗口、主讲锚定分边与发言人筛选条 |

| `timeline` 编年体时间轴 | `clean-doc` 瑞士印刷网格 |
|:---:|:---:|
| <img src="docs/screenshots/timeline-minutes.png" width="420"> | <img src="docs/screenshots/clean-doc-minutes.png" width="420"> |
| 冷调石板灰 + 顶部章节跨度条 + 左时间右事件双栏编年 | 零 JS 纯黑白灰 + 国际橙索引，1px 建筑网格打印最优 |

> 每套 set = 纪要版（发言块结构）+ 总结版（文档结构）成对搭配。模板是自包含 HTML，
> 复制一套目录改改样式就是你的专属模板，`doctor.py --check-template` 帮你把关。

## 🧩 套件架构与 Skill 分工（1 总控 + 3 专精）

本仓库采用 **1 个总控路由（根目录 [SKILL.md](SKILL.md)）+ 3 个专精技能（`skills/`）** 的套件形态：
- **整套安装**：直接安装本仓库 Skill，总控路由会根据输入资产自动串联下游技能，并统一应用运行期交付纪律。
- **按需单装**：每个下游技能均自带前置声明与降级兜底——若未安装 `transcript-kit`，只要直接提供整理好的 Markdown 实录即可独立运行。
- **开发规范与运行纪律分离**：[AGENTS.md](AGENTS.md) 仅约束仓库开发维护者，所有面向使用者的运行期纪律已收口至 `SKILL.md` 与 `skills/` 内部。

| Skill | 定位 | 核心输入 | 核心产出 | 适用场景 |
|---|---|---|---|---|
| **[transcript-kit](skills/transcript-kit/SKILL.md)** | 公用前置层（取稿与润色） | 飞书妙记 URL / 腾讯会议 URL / 本地音频（m4a/mp3/wav） / 已有文档（md/txt/docx/pdf） | 《会议实录（修正）.md》 | 任何会议/培训/访谈的原始转写获取、双源交叉校对与清洗 |
| **[meeting-report](skills/meeting-report/SKILL.md)** | 纪要总结与组件编排 | 《会议实录（修正）.md》 | `访谈纪要.html`、`会议总结.html`、`思维导图.png` | 需要按发言人着色、可搜索的访谈纪要，以及组件密集型会议总结 |
| **[courseware-handout](skills/courseware-handout/SKILL.md)** | 课件图文讲义生成 | 《会议实录（修正）.md》 + 课件 PDF/PPT | `图文讲义.html`、`图文讲义.pdf`、`图文映射矩阵.md` | 培训授课/路演分享，需将 PPT 页图与讲者逐段讲解精准配对 |

> **组合用法**：面对"前半段讲 PPT、后半段自由 Q&A"的混合场次，可先由 `transcript-kit` 统一取稿校对，再按时间分界将前半段交 `courseware-handout` 做图文讲义、后半段交 `meeting-report` 做专题问答纪要，最终合成为单页研报风 HTML/PDF。

---

## 📦 4×2 产物矩阵与前置参数表

### 1. 四种产物形态 × 两种内容密度

| 产物形态 \ 内容密度 | **普通版（忠实还原型）** | **可视化组件丰富版（研报精加工型）** |
|---|---|---|
| **1. 访谈纪要** | 按发言人完整还原对话流，保留原汁原味口语，适合存档与复盘。 | 去寒暄精炼、按**专题问答分区（Q/A 卡片）**重组，穿插对比/步骤/金句组件。 |
| **2. 会议总结** | 按议题提炼标准文字要点、结论列表与待办行动项，结构清爽。 | 就地改写为**表格、数字卡、比例条、象限图、闭环图**，文末附**思维导图**。 |
| **3. 图文讲义** | 课件页图与对应段落原话/润色稿一一配对，方便对照复习。 | 整理为**规范书面语**，补齐行业**专有名词与英文缩写脚注**。 |
| **4. 图文讲义 + 纪要合刊** | 按时间分界线切分，前半段页图配原话、后半段发言记录，一页到底。 | 前半段**书面化图文讲义 + 术语脚注**，后半段**专题问答分区 + 示意组件** + **导图** + **不断表 A4 PDF**。 |

### 2. 自然语言前置参数表

在向 Agent 下达指令时，可直接在口语中指定以下参数（未指定时取默认）：

| 类别 | 参数项 | 可选值 |
|---|---|---|
| **所有资产通用** | 皮肤模板 | `research-report` / `meeting-report` / `dark-tech` / `editorial-press` / `modern-card` / `chat-bubble` / `timeline` / `clean-doc` |
| | 语言风格 | 书面化精炼 / 保留口语化表达 / 去寒暄提炼核心观点 |
| | 时间轴与来源 | 保留时间轴 vs 隐去时间轴；保留来源链接 vs 隐藏来源与录制痕迹 |
| | 外发脱敏 | 内部版 vs 公开脱敏版（隐去内部机构、会议来源、录制与 PPT/笔记字样） |
| | 附加产物 | 文末附全文思维导图 / 导出不断表 A4 打印版 PDF |
| **音视频/链接专属** | 转录与切分 | 本地音频交叉纠错、说话人合并/实名映射、按时间点切分上下半场 |
| **PPT/PDF 课件专属** | 映射与脚注 | 按章节页组 vs 逐页配对、是否补齐专有名词脚注 |

---

## 💬 多维度提示词实例（复制即用）

> **① 精准取稿与纠错（数据提取）**
> “帮我把这段飞书妙记抓下来，用本地录音核对里面的金融专有名词，把分裂的说话人合并实名，输出一份**保留时间轴、口语书面化**的修正实录。”

> **② 研报级深度加工（组件 + 专题问答 + 导图）**
> “用 **editorial-press 纸媒专栏风**整理这次会议：**隐去时间轴和来源链接**，保留发言人；Q&A 部分去掉寒暄，按**专题问答分区**结构化呈现，在对比和流程处加上**示意性组件**，文末附**思维导图**并导出**不断表 A4 PDF**。”

> **③ 混合场次课件融合（图文讲义 + 访谈纪要合刊）**
> “以 **18:36** 为界：前面配合这份 PPT 做成**书面化图文讲义**并补齐专有名词**脚注**；后面做成**保留口语的访谈纪要**；合并成**一个** `research-report` 研报风网页和不断表 PDF。”

> **④ 基于同一份实录的二次衍生（不同受众不同成品）**
> - **给管理层看**：“基于这份实录，提炼成 **1 页纸决策摘要**，只留结论数字卡、风险象限和待办行动项，用 `clean-doc` 极简打印风。”
> - **对外公开发布**：“基于这份实录生成**公开脱敏版**，删掉所有飞书/录音/内部材料字样，只保留公开观点和金句块。”
> - **给新人做培训**：“把实录里的实操话术和避坑经验抽出来，做成带**对比双栏和步骤条**的 SOP 知识卡，用 `dark-tech` 皮肤。”

---

## 📊 功能矩阵

| 维度 | 支持能力 | 实现模块 / 语法 |
|---|---|---|
| **多源输入** | 飞书妙记（自动登录态）、腾讯会议（公开 `/cw/` 链接）、本地文档（md/txt/docx/pdf）、本地录音（faster-whisper / FunASR 分离）、课件（PDF / PPTX 转 PDF） | `fetch_feishu.py`、`fetch_tencent.py`、`extract_text.py`、`asr.py`、`asr_diarize.py` |
| **校对与加工** | 双源交叉校正（命中数硬校验）、说话人合并与重命名（`--rename`）、时间轴保留/隐去、公开版脱敏、图文映射（M1 标号 → M2 矩阵 → M3 校验）、书面化/保留口语化 | `build_transcript.py`、`apply_corrections.py`、`reference/pipeline.md` |
| **可视化组件** | 8 类 `:::` 组件块 + Markdown 表格 + Mermaid 思维导图（`--mindmap`），均带 `≤640px` 响应式断点 | `:::stats`、`:::bars`、`:::steps`（支持 `loop=`）、`:::quadrant`、`:::vs`、`:::quote`、`:::card`、`:::mind`、`.x-table` |
| **模板与导出** | 8 套成对模板（`research-report` / `meeting-report` / `dark-tech` / `editorial-press` / `modern-card` / `chat-bubble` / `timeline` / `clean-doc`）、站内关键词搜索高亮、A4 PDF 不断表打印导出 | `render.py`、`reference/templates/`、Playwright `page.pdf()` |

---

## 🛠️ 安装步骤

### 1. 基础环境（必选）

```bash
git clone https://github.com/jarvislee90s-dot/interview-report-kit.git
cd interview-report-kit

# 建议使用 Python 3.10+
pip install -r requirements.txt
playwright install chromium          # 用于飞书/腾讯会议抓取及 HTML → PDF 打印
```

### 2. 系统外部工具（按需安装）

- **ffmpeg**：音频提取与片段裁剪（`asr.py` / `asr_diarize.py` 依赖），确保在 `PATH` 中可用。
- **Node.js + Mermaid CLI**：用于将 `.mmd` 渲染为高清思维导图 PNG：
  ```bash
  npm install -g @mermaid-js/mermaid-cli
  ```

### 3. 可选扩展依赖

- **本地说话人分离转录**（仅本地音频且需自动区分说话人时）：
  ```bash
  pip install -r requirements-diarize.txt
  ```
- **课件图文讲义与 PPTX 转 PDF**：
  ```bash
  pip install pymupdf                  # PDF 逐页渲染为 1400px JPEG
  pip install pywin32                  # Windows 下配合本机 PowerPoint COM 无损导出 PDF
  ```

### 4. 环境自检

```bash
python scripts/doctor.py             # 检查核心依赖与 6 套模板占位符契约
python -m pytest tests/ -q           # 运行 145 项回归测试
```

---

## 🔀 流水线全景

```
妙记 URL ──① fetch_feishu.py──▶ minutes_raw.json ──② build_transcript.py──▶ 会议实录.md
腾讯 /cw/ ──①′ fetch_tencent.py──▶ minutes_raw.json（同上合流）
本地文档 ──①″ extract_text.py + agent 结构化──▶ minutes_raw.json（同上合流）
仅录音 ──③′ asr_diarize.py + 对话式标记──▶ minutes_raw.json（同上合流）
仅录音快速 ──③ asr.py──▶ transcript.txt ──agent──▶ 会议总结.md（单产物）
                                                                │
本地音频 ──③ asr.py──────────▶ transcript.txt ──④ 校正──▶ 会议实录（修正）.md ──⑤ 润色 ──▶ ✨
                                                                │
                              ⑥ 会议总结.md ◀── LLM 按 pipeline.md 执行 ──⑦ 思维导图.mmd/.png
                                                                │
              ⑧ render.py ──任选模板──▶ 📄 访谈纪要.html  +  📄 会议总结.html
```

- **① 爬取**：Playwright 持久登录态（首跑扫码一次，之后免登），直调妙记内部接口，段落级发言人归属
- **①′①″ 多源输入**：腾讯会议录制分享（公开链接免登录，顺带抓 AI 纪要参考）、本地纪要文档 md/txt/word/pdf（提取+agent 结构化）、任意转写网页（浏览器复制同通道）——统一收口 `minutes_raw.json`
- **③′ 录音分离转录**：FunASR（paraformer-zh + cam++）一次产出转写+说话人标签+时间戳，对话式标记落名；CPU 即可（RTF ≈ 0.3）；仅需快速总结时走 `asr.py` 单产物快速线
- **③ 转录**：自带 ffmpeg + faster-whisper 流水线（HF 源不通自动切镜像、断点续跑）
- **④ 校正**：LLM 双源比对生成规则 → 脚本确定性执行，命中数/段落数硬校验，**改了什么全部可审计**
- **⑤⑥ 润色与总结**：合并同一发言人连续发言为时间块、书面化、段内逻辑分点、关键数字加粗——产物全是**可手工编辑的 markdown**
- **⑦ 导图**：Mermaid mindmap 源文件 + 渲染 PNG
- **⑧ 渲染**：`--mindmap` 一并嵌入；搜索高亮、发言人配色、打印样式模板内建；总结 md 支持章节级 `:::card` 结构化卡片与 `:::mind` 内嵌小导图内容块（笔记/PPT 图片材料的整理内容挂到对应章节）

## 🚀 快速开始

```bash
pip install -r requirements.txt
playwright install chromium          # 爬取用；另需系统安装 ffmpeg 与 Node + mmdc
python scripts/doctor.py             # 环境自检，全 ✅ 再继续

python scripts/fetch_feishu.py <妙记URL>          # 首次弹浏览器扫码，登录态持久化
python scripts/build_transcript.py minutes_raw.json
python scripts/asr.py <本地音频>                    # 可选；无音频跳过校正环节
python scripts/fetch_tencent.py "<腾讯会议/cw/分享URL>"   # 公开分享免登录
python scripts/extract_text.py 会议纪要.docx              # 本地文档→纯文本，agent 再结构化
python scripts/asr_diarize.py 会议录音.m4a                # 仅录音+分发言人（需 requirements-diarize.txt）
# ④⑤⑥⑦ 由 LLM 按 reference/pipeline.md 执行（也可全程手工编辑 markdown）
python scripts/render.py 会议实录（修正）.md --template research-report/minutes --out 访谈纪要.html
python scripts/render.py 会议总结.md --template research-report/summary --mindmap 思维导图.png --out 会议总结.html
```

`render.py` 可以脱离流水线单独使用——任何 markdown + 任意模板，一条命令套壳出 HTML；
markdown 改了重跑一遍即可。`--list-templates` 查看全部模板。

完整示例产物见 [examples/demo-interview/](examples/demo-interview/)（虚构演示数据）。

## 📁 目录结构

```
├── SKILL.md                  # 总控路由技能（解析自然语言参数、按 4×2 矩阵调度下游技能）
├── AGENTS.md                 # 仓库开发与维护约定（仅约束代码开发与模板测试）
├── skills/                   # 三专精技能（transcript-kit / meeting-report / courseware-handout）
├── scripts/                  # 独立 CLI：doctor / fetch_feishu / fetch_tencent / extract_text / build_transcript / asr / asr_diarize / apply_corrections / render / generate_courseware_handout / speaker_check
├── reference/
│   ├── templates/            # 8 套模板 set（minutes + summary 成对）
│   ├── pipeline.md           # LLM 环节操作细则（校正/润色/总结/导图原则）
│   └── feishu-api.md / tencent-api.md   # 转写源接口手册 + 爬取失败手动兜底流程
├── tests/                    # 145 项 pytest（含 doctor↔render 占位符契约锁定）+ 演示数据夹具
├── docs/                     # 设计文档、实施计划与模板截图
├── examples/
│   ├── demo-interview/       # 演示示例：一次虚构路演访谈的全套产物
│   └── showcase-pack/        # 产物样板包：不同皮肤与组件密度的对照成品
└── runs/ / output/           # runs/ 放过程中间稿，output/ 放最终交付成品（均已 gitignore）
```

## 🔒 数据与隐私

`tests/fixtures/` 与 `examples/` 均为**虚构演示数据**（化名发言人、虚构发行人与示例链接）。
真实数据跑流水线时产物只落本机工作目录；飞书登录态（`.auth/`）已被 gitignore，永不入库。

## 📦 发布与安装目录同步

本仓库即 skill 源；本机 agent 使用前同步到技能目录（排除登录态与运行产物）：

```bash
robocopy "E:\LLMproject\Github\interview-report-kit" "C:\Users\bunny\.agents\skills\interview-report-kit" /MIR /XD .git .auth __pycache__ .pytest_cache .playwright-mcp runs output asr_runs /XF "*.pyc"
```

> Git Bash 下须加前缀 `MSYS_NO_PATHCONV=1`（否则 `/MIR` 会被转义成路径导致 exit 16）；robocopy 退出码 ≤7 均为成功。

同步后跑 `python <skill>/scripts/doctor.py` 验证。版本：v1.1.0（多源输入 P1+P2）、v1.2.0（+分离转录）。

## 📄 License

[MIT](LICENSE)
