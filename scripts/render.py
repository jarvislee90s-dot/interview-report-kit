# -*- coding: utf-8 -*-
"""render.py —— markdown + 自包含模板 → HTML。独立 CLI，可脱离流水线单独套壳。
用法：
  python scripts/render.py <md> --template research-report/minutes  [--mindmap x.png] [--out y.html]
  python scripts/render.py --list-templates
模板：reference/templates/<set>/<doc>.html（doc ∈ minutes|summary）。
doc=minutes 需含 <!--#CHAPTER-->/<!--#ENTRY--> 可重复块；doc=summary 只需 {{BODY}}。
summary md 另支持 markdown 表格与内容块（须成对闭合，minutes 版式不支持）：
  :::card 卡片标题            → .ir-card 结构化卡片（内部仅 - 列表/引用/段落）
  :::mind 小导图标题          → .ir-mind base64 内嵌小导图（块内须有 img: <png 路径> 行，
    img: 导图.png                路径相对 md 所在目录解析）
  :::stats                    → 大字数字卡；行格式：数字 | 标签 | 副标签(可选)
  :::bars                     → 比例条；行格式：标签 | 60%
  :::steps [loop=回环说明]    → 步骤条（loop=闭环变体）；行格式：标题 | 说明(可选)
  :::quadrant x=横轴名 y=纵轴名 → 2×2 象限图；行格式：左上/右上/左下/右下 | 标题 | 说明(可选)
  :::vs 左标题 | 右标题       → 对比双栏；行格式：- 左内容 | 右内容
  :::quote                    → 金句块；行：正文，"—— 署名"行转右对齐署名
  :::                         （结束行；md 表格直接写 | a | b | + |---|---| 即可，无需块语法）
"""
import argparse
import base64
import html as html_mod
import re
import sys
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent
TPL_DIR = SKILL_ROOT / "reference" / "templates"
PALETTE = ["#2563EB", "#7C3AED", "#0D9488", "#D97706", "#DC2626", "#DB2777",
           "#059669", "#EA580C", "#4F46E5", "#0891B2", "#65A30D", "#9333EA",
           "#0284C7", "#BE185D", "#4D7C0F", "#C2410C"]

META_RE = re.compile(r"^> (来源|会议时间|发言人|记录来源)：(.+)$", re.M)
ENTRY_RE = re.compile(r"^\*\*(.+?)\*\*(?: ([\d: /–\-—]+))?$")
CH_TIME_RE = re.compile(r"^(.+?)[（(]([\d:][\d: /–\-—]*)[)）]\s*$")
KEY_RE = re.compile(r"\{\{(\w+)\}\}")
ENTRY_KEY_RE = re.compile(r"\{\{(SPEAKER|TS|COLOR|AVATAR|IDX|PARAS_HTML)\}\}")
CHAPTER_KEY_RE = re.compile(r"\{\{(CHAPTER_TITLE|CHAPTER_TIME)\}\}")
IF_BLOCK_RE = re.compile(r"<!--IF:(\w+)-->(.*?)<!--/IF:\1-->", re.S)
IF_KEY_ALIAS = {"MINDMAP": "MINDMAP_B64"}  # 模板 IF 块名 → ctx 键（历史命名不同者在此映射）
CHAPTER_RE = re.compile(r"<!--#CHAPTER-->(.*?)<!--/CHAPTER-->", re.S)
ENTRY_BLOCK_RE = re.compile(r"<!--#ENTRY-->(.*?)<!--/ENTRY-->", re.S)
BLOCK_KEYS = {"CHAPTER_TITLE", "CHAPTER_TIME", "SPEAKER", "TS", "COLOR", "AVATAR", "IDX", "PARAS_HTML"}
COLORS_RE = re.compile(r"<!--COLORS:\s*(.*?)-->", re.S)
COLOR_PAIR_RE = re.compile(r"([\w\s\u4e00-\u9fff]+?)=#([0-9A-Fa-f]{6})")
IR_TYPES = "card|mind|stats|bars|steps|quadrant|vs|quote"  # 内容块类型唯一清单（守卫/识别共用）
IR_BLOCK_RE = re.compile(rf"^:::({IR_TYPES})(?:\s+(.*))?$")
MIND_IMG_RE = re.compile(r"^img:\s*(.+)$")
QUAD_POS = {"左上": "a", "右上": "b", "左下": "c", "右下": "dd"}  # 象限位置 → 配色格（左上绿/右上黄/左下灰/右下红）


def md_inline(s: str) -> str:
    """行内 md → HTML：先整体 escape，再 **x** → <strong>x</strong>。"""
    s = html_mod.escape(s, quote=False)
    return re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)


def avatar_char(name: str) -> str:
    """头像字：剥离英文品牌前缀（如 demo/OceanDemo 及其后空白）后取首字符；空则回退原名首字符。"""
    token = name.strip()
    m = re.match(r"^[A-Za-z][A-Za-z0-9_-]*\s*", token)
    if m and token[m.end():]:
        token = token[m.end():]
    return (token or name)[0]


def _meta_of(src: str) -> dict:
    return {k: v.strip() for k, v in META_RE.findall(src)}


def _split_chapter(heading: str):
    """'一、开场（00:00 – 00:03）' → ('一、开场', '00:00 – 00:03')；括号内非时间范围
    （不含冒号，如（2026）/（重要））不当年份/徽标，整体作标题、time 为空。"""
    m = CH_TIME_RE.match(heading.strip())
    if m and ":" in m.group(2):
        return m.group(1).strip(), m.group(2).strip()
    return heading.strip(), ""


def parse_minutes_md(src: str) -> dict:
    """实录 md → {meta, chapters:[{title, time, entries:[{speaker, ts, paras}]}]}。
    正文取首个 \\n---\\n 之后；`## 标题（时间）` 开新章节；`**发言人** [时间]` 开新时间块（时间可缺省）；
    其余非空行归入当前块 paras；无章节时自动归入唯一章节“发言记录”。头部区域忽略。
    """
    body = src.split("\n---\n", 1)
    body = body[1] if len(body) > 1 else src
    chapters, cur_ch, cur_entry = [], None, None
    for line in body.splitlines():
        line = line.rstrip()
        if line.startswith("## "):
            title, time_ = _split_chapter(line[3:])
            cur_ch = {"title": title, "time": time_, "entries": []}
            chapters.append(cur_ch)
            cur_entry = None
            continue
        em = ENTRY_RE.match(line)
        if em:
            if cur_ch is None:  # 无章节裸格式 → 唯一章节兜底
                cur_ch = {"title": "发言记录", "time": "", "entries": []}
                chapters.append(cur_ch)
            cur_entry = {"speaker": em.group(1).strip(), "ts": (em.group(2) or "").strip(), "paras": []}
            cur_ch["entries"].append(cur_entry)
            continue
        if line.strip() and cur_entry is not None:
            cur_entry["paras"].append(line.strip())
    return {"meta": _meta_of(src), "chapters": chapters}


def _render_card_inner(lines: list) -> str:
    """card 块内部行 → HTML：仅 - 列表/引用/段落 + 行内加粗（不支持标题/hr/嵌套块）。"""
    out, para, ul, bq = [], [], [], []

    def flush():
        nonlocal para, ul, bq
        if para:
            out.append("<p>" + "<br>\n".join(md_inline(x) for x in para) + "</p>")
        if ul:
            out.append("<ul>\n" + "\n".join(f"<li>{md_inline(x)}</li>" for x in ul) + "\n</ul>")
        if bq:
            out.append("<blockquote>\n" + "\n".join(f"<p>{md_inline(x)}</p>" for x in bq) + "\n</blockquote>")
        para, ul, bq = [], [], []

    for raw in lines:
        line = raw.strip()
        if not line:
            flush()
        elif line.startswith("- "):
            if para or bq:
                flush()
            ul.append(line[2:].strip())
        elif line.startswith(">"):
            if para or ul:
                flush()
            bq.append(line.lstrip("> ").strip())
        else:
            if ul or bq:
                flush()
            para.append(line)
    flush()
    return "\n".join(out)


def _split_pipe(row: str) -> list:
    """按未转义的 | 切分（\\| 视为字面量竖线）。"""
    row = row.replace("\\|", "\x00")
    return [c.strip().replace("\x00", "|") for c in row.split("|")]


def _table_cells(row: str) -> list:
    """表格行 → 单元格列表（剥首尾边框 |，按未转义 | 切分，\\| 还原为字面量）。"""
    row = row.strip()
    if row.startswith("|"):
        row = row[1:]
    if row.endswith("|") and not row.endswith("\\|"):
        row = row[:-1]
    return [c.strip().replace("\x00", "|") for c in row.replace("\\|", "\x00").split("|")]


def _render_md_table(tbl: list) -> str:
    """markdown 表格行 → .x-table HTML。tbl[0] 表头、tbl[1] 分隔行、tbl[2:] 数据行。"""
    if len(tbl) < 3:
        sys.exit("❌ 表格需要表头、分隔行（如 |---|---|）与至少一行数据")
    header = _table_cells(tbl[0])
    n = len(header)
    if any(not c for c in header):
        sys.exit("❌ 表格表头存在空单元格")
    sep = _table_cells(tbl[1])
    if len(sep) != n or any(not re.fullmatch(r":?-{3,}:?", c) for c in sep):
        sys.exit(f"❌ 表格分隔行须为 {n} 列 --- 形式（如 |---|---|）")
    rows = [_table_cells(r) for r in tbl[2:]]
    if not rows:
        sys.exit("❌ 表格缺少数据行")
    if any(len(r) != n for r in rows):
        sys.exit(f"❌ 表格列数与表头不一致（表头 {n} 列）")
    head = "<tr>" + "".join(f"<th>{md_inline(c)}</th>" for c in header) + "</tr>"
    body = "\n" + "\n".join("<tr>" + "".join(f"<td>{md_inline(c)}</td>" for c in r) + "</tr>" for r in rows)
    return f'<table class="x-table">\n{head}{body}\n</table>'


def _split_row2(raw: str, kind: str, usage: str) -> list:
    """内容块行按未转义 | 切分为恰好两段，否则响亮失败。"""
    parts = _split_pipe(raw.strip())
    if len(parts) != 2 or not parts[0] or not parts[1]:
        sys.exit(f"❌ :::{kind} 行格式：{usage}")
    return parts


def _render_ir_block(kind: str, title: str, lines: list, base_dir) -> str:
    """内容块 → 自包含 HTML（卡片/小导图/数字卡/比例条/步骤条/象限图/对比双栏/金句块）。"""
    if kind == "card":
        inner = _render_card_inner(lines)
        head = f'<div class="ir-card-title">{md_inline(title)}</div>\n' if title else ""
        return f'<div class="ir-card">\n{head}{inner}\n</div>'
    if kind == "mind":
        img_rel, extra = None, []
        for raw in lines:
            im = MIND_IMG_RE.match(raw.strip())
            if im:
                if img_rel is not None:
                    sys.exit(f"❌ :::mind 块（{title or '无标题'}）出现多行 img:——每个块只允许引用一张导图")
                img_rel = im.group(1).strip()
            elif raw.strip():
                extra.append(raw.strip())
        if img_rel is None:
            sys.exit(f"❌ :::mind 块（{title or '无标题'}）缺少 img: 行——小导图 png 路径须写在块内 img: 行")
        if extra:
            sys.exit(f"❌ :::mind 块（{title or '无标题'}）除 img: 行外含无法识别的内容：{extra[0][:30]}")
        p = Path(img_rel)
        if not p.is_absolute():
            p = (base_dir or Path.cwd()) / p
        try:
            if not p.is_file():
                sys.exit(f"❌ :::mind 引用的导图不存在或不是文件：{p}")
            data = p.read_bytes()
        except OSError as e:
            sys.exit(f"❌ :::mind 导图读取失败：{p}（{e}）")
        if not data.startswith(b"\x89PNG\r\n\x1a\n"):
            sys.exit(f"❌ :::mind 引用的文件不是有效 PNG：{p}")
        b64 = base64.b64encode(data).decode("ascii")
        cap = md_inline(title)
        alt = html_mod.escape(title, quote=True)
        return (f'<figure class="ir-mind">\n<figcaption>{cap}</figcaption>\n'
                f'<img src="data:image/png;base64,{b64}" alt="{alt}">\n</figure>')
    if kind == "stats":
        items = []
        for raw in lines:
            parts = _split_pipe(raw.strip())
            if len(parts) > 3:
                sys.exit("❌ :::stats 行格式：数字 | 标签 | 副标签(可选)（至多三段）")
            if len(parts) < 2 or not parts[0] or not parts[1]:
                sys.exit("❌ :::stats 行格式：数字 | 标签 | 副标签(可选)")
            lbl = md_inline(parts[1]) + (f"<br>{md_inline(parts[2])}" if len(parts) > 2 and parts[2] else "")
            items.append(f'<div class="x-stat"><div class="num">{md_inline(parts[0])}</div>'
                         f'<div class="lbl">{lbl}</div></div>')
        if not items:
            sys.exit("❌ :::stats 块为空")
        return '<div class="x-stats">\n' + "\n".join(items) + "\n</div>"
    if kind == "bars":
        items = []
        for raw in lines:
            lbl, val = _split_row2(raw, "bars", "标签 | 60%")
            m = re.fullmatch(r"\s*(\d{1,3}(?:\.\d+)?)\s*%", val)
            if not m:
                sys.exit(f"❌ :::bars 百分比无法识别（须为 0–100 的数字%）：{raw.strip()[:30]}")
            v = float(m.group(1))
            if v > 100:
                sys.exit(f"❌ :::bars 百分比超出 0–100：{val.strip()}")
            items.append(f'<div class="x-bar"><span>{md_inline(lbl)}</span>'
                         f'<div class="track"><div class="fill" style="width:{v}%"></div></div>'
                         f'<span class="val">{md_inline(val)}</span></div>')
        if not items:
            sys.exit("❌ :::bars 块为空")
        return '<div class="x-bars">\n' + "\n".join(items) + "\n</div>"
    if kind == "steps":
        loop, cap = False, "↺ 闭环，持续迭代"
        a = (title or "").strip()
        if a:
            if a == "loop" or a.startswith("loop="):
                loop = True
                cap = a[5:].strip() or cap
            else:
                sys.exit("❌ :::steps 参数仅支持 loop 或 loop=回环说明")
        items = []
        for raw in lines:
            parts = _split_pipe(raw.strip())
            if len(parts) > 2:
                sys.exit("❌ :::steps 行格式：标题 | 说明(可选)（至多两段）")
            if not parts[0]:
                sys.exit("❌ :::steps 行格式：标题 | 说明(可选)")
            d = f'<div class="d">{md_inline(parts[1])}</div>' if len(parts) > 1 and parts[1] else ""
            items.append(f'<div class="x-step"><div class="t">{md_inline(parts[0])}</div>{d}</div>')
        if len(items) < 2:
            sys.exit("❌ :::steps 至少需要两个步骤")
        out = '<div class="x-steps">\n' + '\n<div class="x-arrow">→</div>\n'.join(items) + "\n</div>"
        if loop:
            cap_esc = html_mod.escape(cap, quote=True)
            out = f'<div class="x-loopwrap">\n{out}\n<div class="x-loopback" data-cap="{cap_esc}"></div>\n</div>'
        return out
    if kind == "quadrant":
        def _axis(k: str):
            m = re.search(rf"{k}=(.+?)(?=\s+[xy]=|$)", title or "")
            return m.group(1).strip() if m else None
        xname = _axis("x") or "维度 X"
        yname = _axis("y") or "维度 Y"
        cells = {"a": None, "b": None, "c": None, "dd": None}
        for raw in lines:
            parts = _split_pipe(raw.strip())
            if len(parts) > 3:
                sys.exit("❌ :::quadrant 行格式：左上/右上/左下/右下 | 标题 | 说明(可选)（至多三段）")
            if len(parts) < 2 or parts[0] not in QUAD_POS or not parts[1]:
                sys.exit("❌ :::quadrant 行格式：左上/右上/左下/右下 | 标题 | 说明(可选)")
            cls = QUAD_POS[parts[0]]
            if cells[cls] is not None:
                sys.exit(f"❌ :::quadrant 位置重复：{parts[0]}（每个象限只允许一行）")
            d = f'<div class="d">{md_inline(parts[2])}</div>' if len(parts) > 2 and parts[2] else ""
            cells[cls] = f'<div class="x-cell {cls}"><div class="t">{md_inline(parts[1])}</div>{d}</div>'
        if any(v is None for v in cells.values()):
            sys.exit("❌ :::quadrant 四个象限（左上/右上/左下/右下）必须齐备")
        quad = "\n".join(cells[k] for k in ("a", "b", "c", "dd"))
        return (f'<div class="quad-wrap">\n<div class="quad-y">{html_mod.escape(yname)} ↑高</div>\n'
                f'<div class="x-quad">\n{quad}\n</div>\n'
                f'<div class="quad-axes"><span>← {html_mod.escape(xname)}：低</span>'
                f'<span>{html_mod.escape(yname)}：↓低 ｜ {html_mod.escape(xname)}：高 →</span></div>\n</div>')
    if kind == "vs":
        parts = _split_pipe((title or "").strip())
        if len(parts) != 2 or not parts[0] or not parts[1]:
            sys.exit("❌ :::vs 开头格式：:::vs 左栏标题 | 右栏标题")
        left, right = [], []
        for raw in lines:
            s = raw.strip()
            if not s.startswith("-"):
                sys.exit("❌ :::vs 行格式：- 左内容 | 右内容")
            seg = _split_pipe(s[1:].strip())
            if len(seg) != 2 or not seg[0] or not seg[1]:
                sys.exit("❌ :::vs 行格式：- 左内容 | 右内容")
            left.append(f"<li>{md_inline(seg[0])}</li>")
            right.append(f"<li>{md_inline(seg[1])}</li>")
        if not left:
            sys.exit("❌ :::vs 块为空")
        return (f'<div class="x-vs">\n<div class="x-vs-col"><h4>{md_inline(parts[0])}</h4>'
                f'<ul>\n' + "\n".join(left) + '\n</ul></div>\n'
                '<div class="x-vs-mid"><span>VS</span></div>\n'
                f'<div class="x-vs-col"><h4>{md_inline(parts[1])}</h4><ul>\n' + "\n".join(right)
                + '\n</ul></div>\n</div>')
    if kind == "quote":
        who, text = None, []
        for raw in lines:
            s = raw.strip()
            m = re.match(r"^——\s*(.+)$", s)
            if m:
                if who is not None:
                    sys.exit("❌ :::quote 出现多行 —— 署名（至多一行）")
                who = m.group(1)
            elif s:
                text.append(s)
        if not text:
            sys.exit("❌ :::quote 块为空")
        body = "<br>".join(md_inline(t) for t in text)
        w = f'<span class="who">—— {md_inline(who)}</span>' if who else ""
        return f'<div class="pullquote">{body}{w}</div>'
    sys.exit(f"❌ 未知内容块类型：{kind}")


def parse_doc_md(src: str, base_dir=None) -> str:
    """极简 md → HTML：h1/h2/hr/表格/ul/blockquote/p + 行内加粗 + ::: 内容块。
    供 summary 模板 {{BODY}}。首个 \\n---\\n 之前视为标题/meta 头部（由模板头部承接），
    不进正文——避免 meta 行在正文重复渲染成引用块。"""
    parts = re.split(r"(?m)^---[ \t]*\r?$", src, maxsplit=1)
    if len(parts) > 1:
        head_lines = [ln.strip() for ln in parts[0].splitlines() if ln.strip()]
        # 仅当 --- 之前全部是标题/meta 行（# 标题或 > 引用）才视为头部剥离；否则 --- 按正文分隔线处理
        if head_lines and all(re.match(r"^(#{1,6}\s|>\s)", ln) for ln in head_lines):
            src = parts[1]
    out, para, ul, bq = [], [], [], []
    fence = False
    blk = None  # [kind, title, lines] —— ::: 内容块收集中

    def flush():
        nonlocal para, ul, bq
        if para:
            out.append("<p>" + "<br>\n".join(md_inline(x) for x in para) + "</p>")
        if ul:
            out.append("<ul>\n" + "\n".join(f"<li>{md_inline(x)}</li>" for x in ul) + "\n</ul>")
        if bq:
            out.append("<blockquote>\n" + "\n".join(f"<p>{md_inline(x)}</p>" for x in bq) + "\n</blockquote>")
        para, ul, bq = [], [], []

    raws = src.splitlines()
    i = 0
    while i < len(raws):
        raw = raws[i]
        i += 1
        line = raw.strip()
        if blk is not None:
            if line == ":::":
                out.append(_render_ir_block(blk[0], blk[1], blk[2], base_dir))
                blk = None
            elif IR_BLOCK_RE.match(line):
                sys.exit(f"❌ 内容块不支持嵌套（{blk[0]} 块内出现：{line[:24]}）")
            else:  # 其他 ::: 前缀行（如误打的 ::::）按块内普通内容处理，不闭合
                blk[2].append(raw)
            continue
        if line.startswith("```"):
            fence = not fence
            flush()
            continue
        if fence:
            continue
        im = IR_BLOCK_RE.match(line)
        if im:
            flush()
            blk = [im.group(1), (im.group(2) or "").strip(), []]
            continue
        if line == ":::":
            flush()
            sys.exit("❌ 孤立的 ::: 结束标记（缺少 ::: 开块行）")
        if line.startswith(":::"):
            flush()
            sys.exit(f"❌ 无法识别的内容块标记：{line[:24]}（支持 card/mind/stats/bars/steps/quadrant/vs/quote，结束行为独立一行 :::）")
        if line.startswith("|"):
            flush()
            tbl = [line]
            while i < len(raws) and raws[i].lstrip().startswith("|"):
                tbl.append(raws[i].strip())
                i += 1
            out.append(_render_md_table(tbl))
            continue
        if not line:
            flush()
        elif line.startswith("### "):
            flush()
            out.append(f"<h3>{md_inline(line[4:].strip())}</h3>")
        elif line.startswith("## "):
            flush()
            out.append(f"<h2>{md_inline(line[3:].strip())}</h2>")
        elif line.startswith("# "):
            flush()
            out.append(f"<h1>{md_inline(line[2:].strip())}</h1>")
        elif re.fullmatch(r"-{3,}|\*{3,}", line):
            flush()
            out.append("<hr>")
        elif line.startswith("- "):
            if para or bq:
                flush()
            ul.append(line[2:].strip())
        elif line.startswith(">"):
            if para or ul:
                flush()
            bq.append(line.lstrip("> ").strip())
        else:
            if ul or bq:
                flush()
            para.append(line)
    if blk is not None:
        sys.exit(f"❌ :::{blk[0]} 块未闭合（缺 ::: 结束行）：{blk[1] or '无标题'}")
    flush()
    return "\n".join(out)


def _expand_entry(skel: str, e: dict) -> str:
    """单遍 re.sub 展开 entry 键：值里含 {{TS}} 等字面量也不会被二次替换（杜绝链式注入）。"""
    paras_html = e.get("paras_html") or "\n".join(f"<p>{md_inline(p)}</p>" for p in e.get("paras", []))
    raw = {"COLOR": str(e.get("color", "")), "AVATAR": str(e.get("avatar", "")),
           "IDX": str(e.get("idx", "")), "PARAS_HTML": paras_html}

    def _r(m):
        k = m.group(1)
        if k == "SPEAKER":
            return html_mod.escape(str(e.get("speaker", "")), quote=False)
        if k == "TS":
            return html_mod.escape(str(e.get("ts", "")), quote=False)
        return raw[k]

    return ENTRY_KEY_RE.sub(_r, skel)


def expand(tpl: str, ctx: dict) -> str:
    """占位符引擎：IF:<KEY> 通用条件块 → #CHAPTER/#ENTRY 可重复块 → 单值 {{KEY}}。
    IF 块在 ctx 对应键为非空字符串时保留内容（剥标记），否则整块删除（{{MINDMAP_B64}}、
    {{DURATION}} 等均可条件承接）；值替换前对模板预扫一次：ctx 键 ∪ 块内键之外的
    {{KEY}} 视为模板错误并列出；替换后不回扫输出（避免正文值里的字面量被误报/二次注入）。
    """
    # 1) 条件块：对应 ctx 键非空保留、空删除（块名经 IF_KEY_ALIAS 映射到 ctx 键）。
    #    支持嵌套（如 IF:DATE 内含 IF:DURATION）：单遍替换后内层标记成为顶层匹配，迭代至不动点
    for _ in range(8):
        resolved = IF_BLOCK_RE.sub(
            lambda m: m.group(2) if str(ctx.get(IF_KEY_ALIAS.get(m.group(1), m.group(1)), "")) else "", tpl)
        if resolved == tpl:
            break
        tpl = resolved

    # 2) 预扫未知占位符（IF 剥离后、任何值替换前）
    unknown = sorted({k for k in KEY_RE.findall(tpl) if k not in set(ctx) | BLOCK_KEYS})
    if unknown:
        sys.exit(f"❌ 模板存在无法解析的占位符：{', '.join(unknown)}")

    # 3) 可重复块：#CHAPTER 内嵌 #ENTRY，按 ctx["chapters"] 逐章展开（单遍替换防注入）
    if "chapters" in ctx:
        def _chapter_block(m):
            inner = m.group(1)
            parts = []
            for ch in ctx["chapters"]:
                seg = inner
                em = ENTRY_BLOCK_RE.search(seg)
                if em:
                    rendered = "".join(_expand_entry(em.group(1), e) for e in ch.get("entries", []))
                    seg = seg[:em.start()] + rendered + seg[em.end():]
                fields = {"CHAPTER_TITLE": ch.get("title", ""), "CHAPTER_TIME": ch.get("time", "")}
                seg = CHAPTER_KEY_RE.sub(
                    lambda m2: html_mod.escape(str(fields[m2.group(1)]), quote=False), seg)
                parts.append(seg)
            return "".join(parts)

        tpl = CHAPTER_RE.sub(_chapter_block, tpl)

    # 4) 单值替换（re.sub 单遍：注入的值不会再被匹配）
    def _single(m):
        v = ctx.get(m.group(1))
        return m.group(0) if not isinstance(v, str) else v

    return KEY_RE.sub(_single, tpl)


def assign_colors(speakers: list, preset: dict) -> dict:
    """按出现顺序分配颜色：preset 优先，其余从 PALETTE 依次取未被 preset/已分配占用的色。"""
    out, used, n_auto = {}, set(preset.values()), 0
    for s in speakers:
        if s in preset:
            out[s] = preset[s]
            continue
        for c in PALETTE:
            if c not in used:
                out[s] = c
                used.add(c)
                break
        else:  # PALETTE 耗尽（发言人超过 16 色）时退回轮转
            out[s] = PALETTE[n_auto % len(PALETTE)]
        n_auto += 1
    return out


def _colors_comment(tpl: str) -> dict:
    """解析模板 `<!--COLORS: 名=#hex,…-->` 预置发言人配色。"""
    preset = {}
    m = COLORS_RE.search(tpl)
    if m:
        for name, hexv in COLOR_PAIR_RE.findall(m.group(1)):
            preset[name.strip()] = "#" + hexv
    return preset


def _strip_colors(tpl: str) -> str:
    return COLORS_RE.sub("", tpl)


def _head_ctx(md_text: str, **head) -> dict:
    """头部单值上下文：显式参数优先，缺省回退 md 元信息；SOURCE_URL 提取纯 URL
    （提不到用整行）；全部 html escape（quote=True）后返回。"""
    meta = _meta_of(md_text)
    parts = [p.strip() for p in meta.get("会议时间", "").split("·") if p.strip()]
    duration = next((p[len("时长"):].strip() for p in parts if p.startswith("时长")), "")
    h1 = re.search(r"^# (.+)$", md_text, re.M)
    src = head.get("source_url") or meta.get("来源", "") or meta.get("记录来源", "")
    um = re.search(r"https?://\S+", src)
    if um:
        src = um.group(0)
    png = head.get("mindmap_png")
    ctx = {
        "TITLE": head.get("title") or (h1.group(1).strip() if h1 else "会议纪要"),
        "KICKER": head.get("kicker") if head.get("kicker") is not None else "MEETING MINUTES",
        "DATE": head.get("date") or (parts[0] if parts else ""),
        "DURATION": head.get("duration") or duration,
        "SPEAKERS_LINE": head.get("speakers_line") or meta.get("发言人", ""),
        "SOURCE_URL": src,
        "MINDMAP_B64": base64.b64encode(png).decode("ascii") if png else "",
    }
    return {k: html_mod.escape(str(v), quote=True) for k, v in ctx.items()}


def _guard_mindmap(tpl: str, png) -> None:
    """导图承接守卫：模板既无 {{MINDMAP_B64}} 也无 IF:MINDMAP 块时，--mindmap 会被静默丢弃——响亮失败。"""
    if png is not None and "{{MINDMAP_B64}}" not in tpl and "<!--IF:MINDMAP-->" not in tpl:
        sys.exit("❌ 该模板不含导图承接块（IF:MINDMAP），无法嵌入 --mindmap；导图请配 summary 版式使用")


def render_minutes(md_text: str, tpl: str, title=None, kicker=None, date=None, duration=None,
                   speakers_line=None, source_url=None, mindmap_png=None) -> str:
    """实录模板渲染：解析 → 配色/头像/序号 → 头部 ctx + chapters → expand。"""
    if any(IR_BLOCK_RE.match(ln.strip()) for ln in md_text.splitlines()):
        sys.exit(f"❌ 内容块（:::{IR_TYPES.replace('|', '/:::')}）仅 summary 版式支持；minutes 版式请删除内容块或改用普通段落")
    _guard_mindmap(tpl, mindmap_png)
    preset = _colors_comment(tpl)
    tpl = _strip_colors(tpl)
    if not CHAPTER_RE.search(tpl):
        sys.exit("❌ minutes 模板必须包含 <!--#CHAPTER-->…<!--/CHAPTER--> 可重复块")
    data = parse_minutes_md(md_text)
    if not any(c["entries"] for c in data["chapters"]):
        sys.exit("❌ 未解析到任何发言块（**发言人** 时间）：输入 md 是否为纪要格式？")
    chapters = data["chapters"]
    speakers = []
    for c in chapters:
        for e in c["entries"]:
            if e["speaker"] not in speakers:
                speakers.append(e["speaker"])
    colors = assign_colors(speakers, preset)
    idx = 0
    for c in chapters:
        for e in c["entries"]:
            idx += 1
            e["color"] = colors[e["speaker"]]
            e["avatar"] = avatar_char(e["speaker"])
            e["idx"] = idx
            e["paras_html"] = "\n".join(f"<p>{md_inline(p)}</p>" for p in e["paras"])
    if not speakers_line:
        speakers_line = "、".join(speakers)
    ctx = _head_ctx(md_text, title=title, kicker=kicker, date=date, duration=duration,
                    speakers_line=speakers_line, source_url=source_url, mindmap_png=mindmap_png)
    ctx["chapters"] = chapters
    return expand(tpl, ctx)


def render_doc(md_text: str, tpl: str, title=None, kicker=None, date=None, duration=None,
               speakers_line=None, source_url=None, mindmap_png=None, base_dir=None) -> str:
    """总结模板渲染：{{BODY}} = parse_doc_md(md_text)；模板缺 {{BODY}} 视为错误。
    base_dir 为 :::mind 块 img: 相对路径的解析基准（缺省调用方 cwd）。"""
    _guard_mindmap(tpl, mindmap_png)
    tpl = _strip_colors(tpl)
    if "{{BODY}}" not in tpl:
        sys.exit("❌ summary 模板必须包含 {{BODY}} 占位符")
    # 思维导图由 --mindmap 注入模板 IF 块；md 自带的导图附录（图片链接/mermaid 源码）整体剥离，避免源码漏出与重复
    md_text = re.split(r"^##\s*附[:：]\s*思维导图.*$", md_text, maxsplit=1, flags=re.M)[0].rstrip() + "\n"
    # summary 缺省 kicker 与 minutes 区分；显式传空串（--kicker ""）表示不显示眉标
    ctx = _head_ctx(md_text, title=title, kicker=kicker if kicker is not None else "MEETING SUMMARY", date=date,
                    duration=duration, speakers_line=speakers_line, source_url=source_url,
                    mindmap_png=mindmap_png)
    ctx["BODY"] = parse_doc_md(md_text, base_dir=base_dir)
    return expand(tpl, ctx)


# 同步块：doctor.py / build_transcript.py / asr.py / fetch_feishu.py / apply_corrections.py / render.py 六个脚本的 GBK 容错保持一致
if sys.platform == "win32":
    for _s in (sys.stdout, sys.stderr):
        if _s and hasattr(_s, "reconfigure"):
            try:
                _s.reconfigure(errors="replace")
            except Exception:
                pass


def main():
    ap = argparse.ArgumentParser(description="markdown + 模板 → HTML 渲染器")
    ap.add_argument("md", nargs="?", type=Path, help="输入 markdown（minutes 或 summary）")
    ap.add_argument("--template", help="模板 <set>/<doc>，doc ∈ minutes|summary")
    ap.add_argument("--mindmap", type=Path, help="思维导图 png（base64 内嵌，触发 IF:MINDMAP）")
    ap.add_argument("--out", type=Path, help="输出 html，缺省 <md>.html")
    ap.add_argument("--title")
    ap.add_argument("--kicker")
    ap.add_argument("--source-url", dest="source_url")
    ap.add_argument("--list-templates", action="store_true", help="列出可用模板")
    a = ap.parse_args()

    if a.list_templates:
        for p in sorted(TPL_DIR.glob("*/*.html")):
            print(f"{p.parent.name}: {p.stem}")
        return
    if not a.md or not a.template:
        sys.exit("用法：python scripts/render.py <md> --template <set>/<doc>（--list-templates 查看可用模板）")
    tpl_path = TPL_DIR / f"{a.template}.html"
    if not tpl_path.exists():
        avail = ", ".join(f"{p.parent.name}/{p.stem}" for p in sorted(TPL_DIR.glob("*/*.html")))
        hint = f"（可用模板：{avail}）" if avail else "（暂无可用模板，--list-templates 查看）"
        sys.exit(f"❌ 模板不存在：{tpl_path}{hint}")
    if not a.md.exists():
        sys.exit(f"❌ 输入文件不存在：{a.md}")
    if a.mindmap and not a.mindmap.exists():
        sys.exit(f"❌ 思维导图文件不存在：{a.mindmap}")

    tpl = tpl_path.read_text(encoding="utf-8")
    md_text = a.md.read_text(encoding="utf-8")
    png = a.mindmap.read_bytes() if a.mindmap else None
    if a.mindmap and ("{{MINDMAP_B64}}" not in tpl and "<!--IF:MINDMAP-->" not in tpl):
        sys.exit("❌ 该模板不含导图承接块（IF:MINDMAP），无法嵌入 --mindmap；导图请配 summary 版式使用")
    head = dict(title=a.title, kicker=a.kicker, source_url=a.source_url, mindmap_png=png)
    if a.template.rsplit("/", 1)[-1] == "minutes":
        out_html = render_minutes(md_text, tpl, **head)
    else:
        out_html = render_doc(md_text, tpl, base_dir=a.md.resolve().parent, **head)

    out = a.out or a.md.with_suffix(".html")
    if out.resolve() == a.md.resolve():
        sys.exit(f"❌ 输出与输入为同一文件，不允许覆盖源 md：{out}")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(out_html, encoding="utf-8")
    print(f"✅ {a.template} ← {a.md.name} → {out}（{out.stat().st_size / 1024:.0f} KB）")


if __name__ == "__main__":
    main()
