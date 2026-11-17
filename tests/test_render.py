# tests/test_render.py
import base64
import struct
import sys
import zlib
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import render as R  # noqa: E402

FIX = Path(__file__).resolve().parent / "fixtures"


def _tiny_png(w=4, h=4, rgb=(240, 68, 68)):
    """struct+zlib 程序生成最小合法 png（8bit RGB 纯色），供 :::mind 块内嵌测试，不依赖三方库。"""
    def chunk(typ, data):
        return (struct.pack(">I", len(data)) + typ + data
                + struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF))
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    raw = b"".join(b"\x00" + bytes(rgb) * w for _ in range(h))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def test_parse_minutes_polished():
    data = R.parse_minutes_md((FIX / "minutes_polished.md").read_text(encoding="utf-8"))
    ch = data["chapters"]
    assert len(ch) == 9
    assert ch[0]["title"].startswith("一、开场交流")
    assert any(e["speaker"] == "demo 张三" and "–" in e["ts"] for c in ch for e in c["entries"])
    assert sum(len(c["entries"]) for c in ch) == 53


def test_parse_minutes_raw_no_chapters():
    data = R.parse_minutes_md((FIX / "minutes_raw.md").read_text(encoding="utf-8"))
    ch = data["chapters"]
    assert len(ch) == 1 and ch[0]["title"] == "发言记录"
    assert len(ch[0]["entries"]) == 150


def test_md_inline_and_doc():
    assert R.md_inline("**a**b<c") == "<strong>a</strong>b&lt;c"
    html = R.parse_doc_md("# T\n\n## S\n\n- x\n\n> q\n\ntext **b**\n\n---\n")
    assert "<h1" in html and "<h2" in html and "<li>x</li>" in html
    assert "<blockquote" in html and "<hr" in html and "<strong>b</strong>" in html


def test_expand_simple_and_if():
    assert R.expand("<t>{{TITLE}}</t>", {"TITLE": "A"}) == "<t>A</t>"
    assert R.expand("<!--IF:MINDMAP-->[{{MINDMAP_B64}}]<!--/IF:MINDMAP-->ok", {"MINDMAP_B64": "x"}) == "[x]ok"
    assert R.expand("<!--IF:MINDMAP-->x<!--/IF:MINDMAP-->ok", {}) == "ok"


def test_expand_repeat_blocks():
    tpl = "<!--#CHAPTER--><h2>{{CHAPTER_TITLE}}</h2><!--#ENTRY--><b>{{SPEAKER}}</b>{{IDX}}<!--/ENTRY--><!--/CHAPTER-->"
    ctx = {"chapters": [{"title": "C1", "time": "", "entries": [
        {"speaker": "甲", "ts": "00:00:01", "paras": ["p1"], "color": "#111", "avatar": "甲", "idx": 1},
        {"speaker": "乙", "ts": "00:00:02", "paras": ["p2"], "color": "#222", "avatar": "乙", "idx": 2}]}]}
    assert R.expand(tpl, ctx) == "<h2>C1</h2><b>甲</b>1<b>乙</b>2"


def test_expand_missing_key_raises():
    try:
        R.expand("{{NOPE}}", {})
        assert False, "should raise SystemExit"
    except SystemExit:
        pass


def test_avatar_and_colors():
    assert R.avatar_char("demo 张三") == "张"
    assert R.avatar_char("赵六") == "赵"
    colors = R.assign_colors(["a", "b"], {})
    assert set(colors) == {"a", "b"} and all(v.startswith("#") for v in colors.values())
    preset = {"a": "#123456"}
    assert R.assign_colors(["a", "b"], preset)["a"] == "#123456"


def test_doctor_render_key_contract_sync():
    import doctor
    ctx_keys = {"TITLE", "KICKER", "DATE", "DURATION", "SPEAKERS_LINE", "SOURCE_URL", "MINDMAP_B64", "BODY"}
    block_keys = {"CHAPTER_TITLE", "CHAPTER_TIME", "SPEAKER", "COLOR", "AVATAR", "TS", "PARAS_HTML", "IDX"}
    assert doctor.KNOWN_KEYS == ctx_keys | block_keys


def test_render_doc_end_to_end():
    out = R.render_doc((FIX / "summary.md").read_text(encoding="utf-8"),
                       "tpl {{BODY}}", title="T", kicker="K", date="D", duration="1:00",
                       speakers_line="S", source_url="U", mindmap_png=None)
    assert "{{" not in out and "IF:MINDMAP" not in out and "<h2" in out


def test_render_minutes_requires_chapter_block():
    try:
        R.render_minutes((FIX / "minutes_polished.md").read_text(encoding="utf-8"),
                         "no chapter block here")
        assert False, "should raise SystemExit"
    except SystemExit:
        pass


def test_render_minutes_requires_entries():
    tpl = "<!--#CHAPTER--><!--#ENTRY-->{{SPEAKER}}<!--/ENTRY--><!--/CHAPTER-->"
    try:
        R.render_minutes("# 空文档\n\n这里没有任何发言块\n", tpl)
        assert False, "should raise SystemExit"
    except SystemExit:
        pass


def test_render_doc_requires_body():
    try:
        R.render_doc((FIX / "summary.md").read_text(encoding="utf-8"), "tpl")
        assert False, "should raise SystemExit"
    except SystemExit:
        pass


def test_split_chapter_paren_fallbacks():
    assert R._split_chapter("四、展望（2026）") == ("四、展望（2026）", "")
    assert R._split_chapter("三、业务介绍（重要）") == ("三、业务介绍（重要）", "")
    assert R._split_chapter("一、开场（00:00 – 00:03）") == ("一、开场", "00:00 – 00:03")


def test_entry_single_pass_no_injection():
    tpl = "<!--#CHAPTER--><!--#ENTRY-->{{SPEAKER}}|{{TS}}<!--/ENTRY--><!--/CHAPTER-->"
    ctx = {"chapters": [{"title": "C", "time": "", "entries": [
        {"speaker": "{{TS}}", "ts": "00:00:01", "paras": [], "color": "#111", "avatar": "x", "idx": 1}]}]}
    assert R.expand(tpl, ctx) == "{{TS}}|00:00:01"


def test_assign_colors_skips_preset():
    colors = R.assign_colors(["a", "b"], {"a": "#2563EB"})
    assert colors["a"] == "#2563EB" and colors["b"] == "#7C3AED"


def test_mindmap_requires_template_hook():
    tpl_min = "<!--#CHAPTER--><h2>{{CHAPTER_TITLE}}</h2><!--#ENTRY-->{{SPEAKER}} {{TS}}<!--/ENTRY--><!--/CHAPTER-->"
    try:
        R.render_minutes((FIX / "minutes_polished.md").read_text(encoding="utf-8"), tpl_min,
                         mindmap_png=b"\x89PNG")
        assert False, "render_minutes should raise SystemExit"
    except SystemExit:
        pass
    try:
        R.render_doc("# 标题\n\n正文", "tpl {{BODY}}", mindmap_png=b"\x89PNG")
        assert False, "render_doc should raise SystemExit"
    except SystemExit:
        pass


def test_render_doc_strips_mindmap_appendix():
    md = "# T\n\n正文段。\n\n## 附：思维导图\n\n![x](./x.png)\n\n```mermaid\nmindmap\n  root((r))\n```\n"
    out = R.render_doc(md, "tpl {{BODY}}")
    assert "正文段" in out
    assert "附：思维导图" not in out and "mindmap" not in out and "root((r))" not in out


def test_parse_doc_skips_fences():
    html = R.parse_doc_md("段a\n\n```\ncode line\n```\n\n段b\n")
    assert "<p>段a" in html and "段b" in html and "code line" not in html


def test_parse_entry_without_ts():
    src = "# t\n\n---\n\n## 一、章\n\n**张三**\n\n正文甲\n\n**李四** 00:00:09\n\n正文乙\n"
    data = R.parse_minutes_md(src)
    es = data["chapters"][0]["entries"]
    assert es[0]["speaker"] == "张三" and es[0]["ts"] == "" and es[0]["paras"] == ["正文甲"]
    assert es[1]["speaker"] == "李四" and es[1]["ts"] == "00:00:09"


def test_colors_work_for_spk_labels():
    colors = R.assign_colors(["spk:0", "spk:1"], {})
    assert set(colors) == {"spk:0", "spk:1"} and all(v.startswith("#") for v in colors.values())


def test_all_templates_render_no_ts_minutes():
    md = "# t\n\n---\n\n**甲**\n\n大家好\n\n**乙** 00:00:05\n\n谢谢\n"
    tdir = Path(__file__).resolve().parent.parent / "reference" / "templates"
    for tset in ("chat-bubble", "clean-doc", "modern-card", "research-report", "timeline"):
        tpl = (tdir / tset / "minutes.html").read_text(encoding="utf-8")
        html = R.render_minutes(md, tpl)
        assert "大家好" in html and "谢谢" in html, tset


# ---------- summary 内容块 :::card / :::mind ----------

def test_card_block_renders_list_quote_para_bold_and_escapes():
    md = (":::card **要点**<b>卡</b>\n"
          "\n"
          "第一段 **加粗** 文字\n"
          "续行同段\n"
          "\n"
          "- 甲 **乙**\n"
          "- 丙\n"
          "\n"
          "> 引用一句\n"
          ":::\n"
          "块后正文\n")
    html = R.parse_doc_md(md)
    assert '<div class="ir-card">' in html
    # 标题走 md_inline：先 escape 再 **x** → strong
    assert '<div class="ir-card-title"><strong>要点</strong>&lt;b&gt;卡&lt;/b&gt;</div>' in html
    assert "<p>第一段 <strong>加粗</strong> 文字<br>\n续行同段</p>" in html
    assert "<ul>\n<li>甲 <strong>乙</strong></li>\n<li>丙</li>\n</ul>" in html
    assert "<blockquote>\n<p>引用一句</p>\n</blockquote>" in html
    assert "<p>块后正文</p>" in html
    assert html.index("<p>第一段") < html.index("<ul>") < html.index("<blockquote>")


def test_card_block_without_title_has_no_title_div():
    html = R.parse_doc_md(":::card\n- 无标题项\n:::\n")
    assert '<div class="ir-card">' in html
    assert "ir-card-title" not in html
    assert "<li>无标题项</li>" in html


def test_mind_block_embeds_png_resolved_against_base_dir(tmp_path):
    png = tmp_path / "map.png"
    png.write_bytes(_tiny_png())
    md = "# 总结\n\n:::mind 小导图\nimg: map.png\n:::\n"
    html = R.parse_doc_md(md, base_dir=tmp_path)
    b64 = base64.b64encode(png.read_bytes()).decode("ascii")
    assert '<figure class="ir-mind">' in html
    assert "<figcaption>小导图</figcaption>" in html
    assert f'<img src="data:image/png;base64,{b64}" alt="小导图">' in html


def test_mind_block_relative_img_uses_cwd_when_base_dir_absent(tmp_path, monkeypatch):
    (tmp_path / "m.png").write_bytes(_tiny_png())
    monkeypatch.chdir(tmp_path)
    html = R.parse_doc_md(":::mind 图\nimg: m.png\n:::\n")
    assert 'class="ir-mind"' in html


def test_mind_block_accepts_absolute_img_path(tmp_path):
    png = tmp_path / "abs.png"
    png.write_bytes(_tiny_png())
    html = R.parse_doc_md(f":::mind 图\nimg: {png}\n:::\n")
    b64 = base64.b64encode(png.read_bytes()).decode("ascii")
    assert f"base64,{b64}" in html


def test_mind_block_caption_renders_inline_and_alt_is_literal(tmp_path):
    (tmp_path / "m.png").write_bytes(_tiny_png())
    html = R.parse_doc_md(":::mind **导**图\nimg: m.png\n:::\n", base_dir=tmp_path)
    # figcaption 走 md_inline（strong），alt 只做原样 escape（** 保留）
    assert "<figcaption><strong>导</strong>图</figcaption>" in html
    assert 'alt="**导**图"' in html


def test_blocks_render_in_source_order(tmp_path):
    (tmp_path / "m.png").write_bytes(_tiny_png())
    md = (":::card 卡一\n- a\n:::\n\n"
          ":::mind 图二\nimg: m.png\n:::\n\n"
          ":::card 卡三\n- c\n:::\n")
    html = R.parse_doc_md(md, base_dir=tmp_path)
    assert html.index('<div class="ir-card-title">卡一</div>') \
        < html.index('<figure class="ir-mind">') \
        < html.index('<div class="ir-card-title">卡三</div>')
    assert html.count('class="ir-card"') == 2 and html.count('class="ir-mind"') == 1


def test_blocks_stay_inside_their_chapters():
    md = ("# 总结\n\n## 章一\n\n正文甲\n\n:::card 卡甲\n- x\n:::\n\n正文乙\n\n"
          "## 章二\n\n:::card 卡乙\n- y\n:::\n")
    html = R.parse_doc_md(md)
    assert html.index("<h2>章一</h2>") \
        < html.index('<div class="ir-card-title">卡甲</div>') \
        < html.index("正文乙") \
        < html.index("<h2>章二</h2>") \
        < html.index('<div class="ir-card-title">卡乙</div>')


def test_fence_lines_are_literal_not_block_syntax():
    md = "段前\n\n```\n:::card 伪块\n- 不解析\n:::\n```\n\n段后\n"
    html = R.parse_doc_md(md)
    assert "ir-card" not in html and "伪块" not in html
    assert "段前" in html and "段后" in html


def test_close_marker_requires_exact_three_colons():
    md = ":::card T\n:::: 四冒号\n::: 尾随文字\n正文\n:::\n后文\n"
    html = R.parse_doc_md(md)
    assert html.count('class="ir-card"') == 1
    assert ":::: 四冒号" in html and "::: 尾随文字" in html
    assert "<p>后文</p>" in html


def test_unclosed_block_at_eof_exits():
    for kind in ("card", "mind"):
        with pytest.raises(SystemExit, match="未闭合"):
            R.parse_doc_md(f"## 章\n\n:::{kind} 卡\n- x\n")


def test_orphan_close_marker_exits():
    with pytest.raises(SystemExit, match="孤立"):
        R.parse_doc_md("正文一段\n\n:::\n\n正文二段\n")


def test_nested_block_marker_exits():
    for inner in (":::card 内卡", ":::mind 内图"):
        with pytest.raises(SystemExit, match="嵌套"):
            R.parse_doc_md(f":::card 外卡\n{inner}\n:::\n")


def test_mind_block_without_img_line_exits():
    with pytest.raises(SystemExit, match="缺少 img"):
        R.parse_doc_md(":::mind 图\n:::\n")


def test_mind_block_with_extra_line_exits(tmp_path):
    (tmp_path / "m.png").write_bytes(_tiny_png())
    with pytest.raises(SystemExit, match="无法识别"):
        R.parse_doc_md(":::mind 图\nimg: m.png\n备注行\n:::\n", base_dir=tmp_path)


def test_mind_block_missing_png_file_exits(tmp_path):
    with pytest.raises(SystemExit, match="不存在"):
        R.parse_doc_md(":::mind 图\nimg: 无此文件.png\n:::\n", base_dir=tmp_path)


def test_minutes_layout_rejects_block_syntax():
    tpl = "<!--#CHAPTER--><!--#ENTRY-->{{SPEAKER}}<!--/ENTRY--><!--/CHAPTER-->"
    for marker in (":::card 卡", ":::mind 图"):
        md = f"# t\n\n---\n\n## 一、章\n\n**甲** 00:00:01\n\n大家好\n\n{marker}\n内容\n:::\n"
        with pytest.raises(SystemExit, match="仅 summary 版式支持"):
            R.render_minutes(md, tpl)


def test_minutes_without_blocks_renders_unchanged():
    md = ("# t\n\n---\n\n## 一、章（00:00 – 00:03）\n\n"
          "**甲** 00:00:01\n\n大家好\n\n**乙** 00:00:05\n\n谢谢\n")
    tpl = ("<!--#CHAPTER--><h2>{{CHAPTER_TITLE}}</h2><!--#ENTRY-->"
           "{{SPEAKER}} {{TS}} {{PARAS_HTML}}<!--/ENTRY--><!--/CHAPTER-->")
    out = R.render_minutes(md, tpl)
    assert "大家好" in out and "谢谢" in out and "一、章" in out
    assert "ir-card" not in out and "ir-mind" not in out


def test_render_doc_end_to_end_with_blocks(tmp_path):
    png = tmp_path / "导图.png"
    png.write_bytes(_tiny_png())
    md = ("# 总结报告\n\n## 重点\n\n:::card 结论\n- 关键 **点**\n:::\n\n"
          ":::mind 小导图\nimg: 导图.png\n:::\n")
    out = R.render_doc(md, "tpl {{BODY}}", base_dir=tmp_path)
    assert "{{" not in out
    assert '<div class="ir-card-title">结论</div>' in out
    assert "<li>关键 <strong>点</strong></li>" in out
    assert "<figcaption>小导图</figcaption>" in out
    assert f"base64,{base64.b64encode(png.read_bytes()).decode('ascii')}" in out


# ---------- 通用 IF 条件块（IF:KEY → ctx 键；IF:MINDMAP 别名 → MINDMAP_B64） ----------

def test_expand_generic_if_keeps_block_and_expands_inner_placeholder():
    tpl = "{{DATE}}<!--IF:DURATION-->（时长 {{DURATION}}）<!--/IF:DURATION--> · {{SPEAKERS_LINE}}"
    ctx = {"DATE": "2026-11-16", "DURATION": "1:00:00", "SPEAKERS_LINE": "张三、李四"}
    assert R.expand(tpl, ctx) == "2026-11-16（时长 1:00:00） · 张三、李四"


def test_expand_generic_if_drops_block_when_key_empty_or_missing():
    tpl = "{{DATE}}<!--IF:DURATION-->（时长 {{DURATION}}）<!--/IF:DURATION--> · {{SPEAKERS_LINE}}"
    assert R.expand(tpl, {"DATE": "D", "DURATION": "", "SPEAKERS_LINE": "S"}) == "D · S"
    assert R.expand(tpl, {"DATE": "D", "SPEAKERS_LINE": "S"}) == "D · S"


def test_expand_generic_if_substitution_is_single_pass():
    # 保留块内的单值替换单遍完成：值里的字面量不二次展开（同 entry 的防注入语义）
    out = R.expand("<!--IF:DURATION-->[{{DURATION}}]<!--/IF:DURATION-->",
                   {"DURATION": "{{DATE}}", "DATE": "D"})
    assert out == "[{{DATE}}]"


def test_prescan_accepts_placeholders_inside_if_blocks():
    # 键在 ctx：保留的 IF 块内占位符不算未知占位符（预扫在 IF 剥离后进行）
    assert R.expand("<!--IF:DURATION-->{{DURATION}}<!--/IF:DURATION-->", {"DURATION": "1:00"}) == "1:00"
    # 键缺失：块整体删除，块内占位符不参与预扫
    assert R.expand("<!--IF:DURATION-->{{NOPE}}<!--/IF:DURATION-->ok", {}) == "ok"


def test_expand_if_mindmap_alias_uses_mindmap_b64_key():
    assert R.IF_KEY_ALIAS == {"MINDMAP": "MINDMAP_B64"}
    img = '<img class="mindmap-img" src="data:image/png;base64,{{MINDMAP_B64}}">'
    assert R.expand(f"<!--IF:MINDMAP-->{img}<!--/IF:MINDMAP-->",
                    {"MINDMAP_B64": "QUJD"}) == img.replace("{{MINDMAP_B64}}", "QUJD")
    assert R.expand("<!--IF:MINDMAP-->x<!--/IF:MINDMAP-->", {"MINDMAP_B64": ""}) == ""


def test_render_doc_injects_mindmap_into_if_block_and_drops_it_without_png(tmp_path):
    png = tmp_path / "map.png"
    png.write_bytes(_tiny_png())
    tpl = ('tpl {{BODY}}<!--IF:MINDMAP-->'
           '<img class="mindmap-img" src="data:image/png;base64,{{MINDMAP_B64}}"><!--/IF:MINDMAP-->')
    md = "# 总结\n\n正文段。\n"
    out = R.render_doc(md, tpl, mindmap_png=png.read_bytes())
    b64 = base64.b64encode(png.read_bytes()).decode("ascii")
    assert f'src="data:image/png;base64,{b64}"' in out and "IF:MINDMAP" not in out
    out_plain = R.render_doc(md, tpl)
    assert "IF:MINDMAP" not in out_plain and "mindmap-img" not in out_plain


def test_guard_mindmap_still_rejects_template_without_mindmap_hook():
    # 通用 IF 块（IF:DURATION）不算导图承接块：_guard_mindmap 行为不变
    tpl = "tpl {{BODY}}<!--IF:DURATION-->x<!--/IF:DURATION-->"
    with pytest.raises(SystemExit, match="IF:MINDMAP"):
        R.render_doc("# 总结\n\n正文段。\n", tpl, mindmap_png=b"\x89PNG")


def test_clean_doc_summary_meta_duration_both_forms():
    tdir = Path(__file__).resolve().parent.parent / "reference" / "templates"
    tpl = (tdir / "clean-doc" / "summary.html").read_text(encoding="utf-8")
    md_dur = ("# 总结\n\n> 来源：https://example.com/a\n"
              "> 会议时间：2026-11-16 · 时长 1:00:00\n> 发言人：张三、李四\n\n正文段。\n")
    out = R.render_doc(md_dur, tpl)
    assert '<div class="meta-panel">2026-11-16（时长 1:00:00） · 张三、李四</div>' in out
    out_no = R.render_doc(md_dur.replace(" · 时长 1:00:00", ""), tpl)
    assert '<div class="meta-panel">2026-11-16 · 张三、李四</div>' in out_no
    assert "（时长" not in out_no and "IF:" not in out_no


def test_clean_doc_summary_duration_html_escaped():
    # DURATION 含 HTML 特殊字符：_head_ctx 以 quote=True escape 后再入模板
    tdir = Path(__file__).resolve().parent.parent / "reference" / "templates"
    tpl = (tdir / "clean-doc" / "summary.html").read_text(encoding="utf-8")
    md = "# 总结\n\n> 发言人：张三\n\n正文段。\n"
    out = R.render_doc(md, tpl, date="2026-11-16", duration='1"00')
    assert "（时长 1&quot;00）" in out


# ---------- summary 可视化组件：md 表格 ----------

def test_md_table_renders_header_rows_and_escaped_bold_cells():
    md = "| 项目 | 数值 |\n|---|---|\n| **加粗**<b> | 42 |\n| 普通 | 7 |\n"
    html = R.parse_doc_md(md)
    assert '<table class="x-table">\n<tr><th>项目</th><th>数值</th></tr>' in html
    # 单元格走 md_inline：先 escape 再 **x** → strong
    assert "<tr><td><strong>加粗</strong>&lt;b&gt;</td><td>42</td></tr>" in html
    assert "<tr><td>普通</td><td>7</td></tr>" in html
    assert html.count("<tr>") == 3 and html.endswith("</table>")


def test_md_table_missing_separator_row_exits():
    with pytest.raises(SystemExit, match="分隔行"):
        R.parse_doc_md("| 项目 | 数值 |\n| 42 | 7 |\n")


def test_md_table_ragged_column_count_exits():
    with pytest.raises(SystemExit, match="列数与表头不一致"):
        R.parse_doc_md("| 项目 | 数值 |\n|---|---|\n| 只有一列 |\n")


def test_md_table_without_data_rows_exits():
    with pytest.raises(SystemExit, match="至少一行数据"):
        R.parse_doc_md("| 项目 | 数值 |\n|---|---|\n")


def test_md_table_separator_column_count_mismatch_exits():
    # 分隔行 1 列、表头 2 列：列数须逐列对齐
    with pytest.raises(SystemExit, match="分隔行须为 2 列"):
        R.parse_doc_md("| a | b |\n|---|\n| 1 | 2 |\n")


def test_md_table_separator_must_be_dash_form():
    # 仅含 |-: 空格且有 -- 还不够：每格须为 --- 及以上（可带对齐冒号）
    with pytest.raises(SystemExit, match="分隔行须为"):
        R.parse_doc_md("| a | b |\n|--|--|\n| 1 | 2 |\n")
    html = R.parse_doc_md("| a | b |\n|:---|---:|\n| 1 | 2 |\n")
    assert '<th>a</th><th>b</th>' in html


def test_md_table_escaped_pipe_stays_inside_cell():
    # \| 为字面量竖线，不参与切列（表头与数据行同规则）
    md = "| A\\|B | C |\n|---|---|\n| 1\\|2 | 3 |\n"
    html = R.parse_doc_md(md)
    assert "<th>A|B</th><th>C</th>" in html
    assert "<td>1|2</td><td>3</td>" in html
    assert html.count("<td>") == 2


def test_md_table_separator_cell_cannot_be_empty():
    # |---|| 第二格为空：列数虽为 2，逐格 :?-{3,}:? 校验不过
    with pytest.raises(SystemExit, match="分隔行须为 2 列"):
        R.parse_doc_md("| a | b |\n|---||\n| 1 | 2 |\n")


def test_md_table_rows_inside_fence_are_literal():
    md = ("段前\n\n```\n"
          "| 伪表 | 头 |\n|---|---|\n| 1 | 2 |\n"
          "```\n\n段后\n")
    html = R.parse_doc_md(md)
    assert "x-table" not in html and "<table" not in html
    assert "| 伪表 | 头 |" not in html
    assert "<p>段前</p>" in html and "<p>段后</p>" in html


# ---------- summary 可视化组件：:::stats ----------

def test_stats_renders_num_label_and_optional_sub_label():
    md = ":::stats\n42 | **位**学员 | 覆盖 3 城\n7 | 场次\n:::\n"
    html = R.parse_doc_md(md)
    assert '<div class="x-stats">' in html
    assert ('<div class="x-stat"><div class="num">42</div>'
            '<div class="lbl"><strong>位</strong>学员<br>覆盖 3 城</div></div>') in html
    # 副标签缺省：lbl 只含标签，不带 <br>
    assert '<div class="x-stat"><div class="num">7</div><div class="lbl">场次</div></div>' in html
    assert html.count('class="x-stat"') == 2


def test_stats_row_without_label_exits():
    with pytest.raises(SystemExit, match=":::stats 行格式"):
        R.parse_doc_md(":::stats\n只有数字\n:::\n")


def test_stats_row_with_extra_columns_exits():
    with pytest.raises(SystemExit, match="至多三段"):
        R.parse_doc_md(":::stats\n1 | 标签 | 副标签 | 多余\n:::\n")


# ---------- summary 可视化组件：:::bars ----------

def test_bars_renders_label_track_fill_and_value():
    md = ":::bars\n满意度 | 96.5%\n:::\n"
    html = R.parse_doc_md(md)
    assert '<div class="x-bars">' in html
    assert ('<div class="x-bar"><span>满意度</span>'
            '<div class="track"><div class="fill" style="width:96.5%"></div></div>'
            '<span class="val">96.5%</span></div>') in html


def test_bars_over_100_percent_exits():
    # 最终语义：>100% 响亮失败（早期 min(v,100) 静默截断已废弃）
    with pytest.raises(SystemExit, match="百分比超出"):
        R.parse_doc_md(":::bars\n覆盖 | 120%\n:::\n")


def test_bars_accepts_exactly_100_and_decimal_width():
    html = R.parse_doc_md(":::bars\n覆盖 | 100%\n精算 | 33.333%\n:::\n")
    assert 'style="width:100.0%"' in html
    assert 'style="width:33.333%"' in html


def test_bars_boundary_and_out_of_shape_values_exit():
    for val in ("-20%", "1000%"):
        with pytest.raises(SystemExit, match="百分比无法识别"):
            R.parse_doc_md(f":::bars\nX | {val}\n:::\n")


def test_bars_unrecognized_percentage_exits():
    with pytest.raises(SystemExit, match="百分比无法识别"):
        R.parse_doc_md(":::bars\n满意度 | 很高\n:::\n")


def test_bars_percentage_must_be_whole_value():
    # 不再是"行内含 %即可"：`20% 到 80%` 这类多余文本也判为无法识别
    with pytest.raises(SystemExit, match="百分比无法识别"):
        R.parse_doc_md(":::bars\n区间 | 20% 到 80%\n:::\n")


def test_bars_row_without_two_cells_exits():
    with pytest.raises(SystemExit, match=":::bars 行格式"):
        R.parse_doc_md(":::bars\n只有标签\n:::\n")


# ---------- summary 可视化组件：:::steps ----------

def test_steps_renders_titles_descriptions_and_arrows():
    md = ":::steps\n访谈 | 覆盖 **20** 人\n设计\n:::\n"
    html = R.parse_doc_md(md)
    assert '<div class="x-steps">' in html
    assert '<div class="x-step"><div class="t">访谈</div><div class="d">覆盖 <strong>20</strong> 人</div></div>' in html
    # 说明可省：无 <div class="d">
    assert '<div class="x-step"><div class="t">设计</div></div>' in html
    assert html.count('<div class="x-arrow">→</div>') == 1
    assert html.index("访谈") < html.index("x-arrow") < html.index("设计")


def test_steps_loop_variant_wraps_and_sets_data_cap():
    md = ":::steps loop=回访后持续优化\n访谈\n设计\n:::\n"
    html = R.parse_doc_md(md)
    assert '<div class="x-loopwrap">' in html
    assert html.index('class="x-loopwrap"') < html.index('class="x-steps"') < html.index('class="x-loopback"')
    assert '<div class="x-loopback" data-cap="回访后持续优化"></div>' in html


def test_steps_loop_without_caption_uses_default_text():
    html = R.parse_doc_md(":::steps loop\n访谈\n设计\n:::\n")
    assert '<div class="x-loopback" data-cap="↺ 闭环，持续迭代"></div>' in html


def test_steps_loop_caption_is_attribute_escaped():
    # data-cap 走 html escape(quote=True)：引号与尖括号不得破坏属性
    html = R.parse_doc_md(':::steps loop=走"查"<通>\n访谈\n设计\n:::\n')
    assert 'data-cap="走&quot;查&quot;&lt;通&gt;"' in html


def test_steps_with_fewer_than_two_steps_exits():
    with pytest.raises(SystemExit, match="至少需要两个步骤"):
        R.parse_doc_md(":::steps\n只有一步\n:::\n")


def test_steps_rejects_unknown_parameter():
    # 参数仅支持 loop 或 loop=说明；looper 这类拼写错误不得静默当作无参数
    with pytest.raises(SystemExit, match="参数仅支持 loop"):
        R.parse_doc_md(":::steps looper\nA\nB\n:::\n")


def test_steps_row_with_extra_columns_exits():
    with pytest.raises(SystemExit, match="至多两段"):
        R.parse_doc_md(":::steps\nA | 说明 | 多余\nB\n:::\n")


# ---------- summary 可视化组件：:::quadrant ----------

def test_quadrant_renders_axes_and_four_cells():
    md = (":::quadrant x=投入 y=产出\n"
          "左上 | 高潜 | 加码\n"
          "右上 | 明星\n"
          "左下 | 观察\n"
          "右下 | 复盘 | 收缩\n"
          ":::\n")
    html = R.parse_doc_md(md)
    assert '<div class="quad-wrap">' in html
    assert '<div class="quad-y">产出 ↑高</div>' in html
    assert '<div class="x-cell a"><div class="t">高潜</div><div class="d">加码</div></div>' in html
    assert '<div class="x-cell b"><div class="t">明星</div></div>' in html
    assert '<div class="x-cell c"><div class="t">观察</div></div>' in html
    assert '<div class="x-cell dd"><div class="t">复盘</div><div class="d">收缩</div></div>' in html
    assert html.count('class="x-cell ') == 4
    assert '<span>← 投入：低</span><span>产出：↓低 ｜ 投入：高 →</span>' in html


def test_quadrant_axis_names_default_when_x_and_y_absent():
    html = R.parse_doc_md(":::quadrant\n左上 | A\n右上 | B\n左下 | C\n右下 | D\n:::\n")
    assert '<div class="quad-y">维度 Y ↑高</div>' in html
    assert '<span>← 维度 X：低</span><span>维度 Y：↓低 ｜ 维度 X：高 →</span>' in html


def test_quadrant_invalid_position_exits():
    with pytest.raises(SystemExit, match=":::quadrant 行格式"):
        R.parse_doc_md(":::quadrant\n中间 | 标题\n:::\n")


def test_quadrant_missing_cell_exits():
    with pytest.raises(SystemExit, match="必须齐备"):
        R.parse_doc_md(":::quadrant\n左上 | A\n右上 | B\n左下 | C\n:::\n")


def test_quadrant_duplicate_position_exits():
    with pytest.raises(SystemExit, match="位置重复"):
        R.parse_doc_md(":::quadrant\n左上 | A\n左上 | A2\n右上 | B\n左下 | C\n右下 | D\n:::\n")


def test_quadrant_row_with_extra_columns_exits():
    with pytest.raises(SystemExit, match="至多三段"):
        R.parse_doc_md(":::quadrant\n左上 | A | 说明 | 多余\n右上 | B\n左下 | C\n右下 | D\n:::\n")


def test_quadrant_axis_names_may_contain_spaces():
    # x=/y= 名字允许含空格：以「下一个 x=/y= 或行尾」为界
    html = R.parse_doc_md(
        ":::quadrant x=风险 维度 y=价值 维度\n左上 | A\n右上 | B\n左下 | C\n右下 | D\n:::\n")
    assert '<div class="quad-y">价值 维度 ↑高</div>' in html
    assert "<span>← 风险 维度：低</span>" in html
    assert "<span>价值 维度：↓低 ｜ 风险 维度：高 →</span>" in html


def test_quadrant_axis_names_accept_swapped_order():
    html = R.parse_doc_md(
        ":::quadrant y=产出 x=投入\n左上 | A\n右上 | B\n左下 | C\n右下 | D\n:::\n")
    assert '<div class="quad-y">产出 ↑高</div>' in html
    assert "<span>← 投入：低</span><span>产出：↓低 ｜ 投入：高 →</span>" in html


# ---------- summary 可视化组件：:::vs ----------

def test_vs_renders_two_columns_and_badge():
    md = ":::vs 现状 | 目标\n- 手工 | 自动\n- **慢** | 快\n:::\n"
    html = R.parse_doc_md(md)
    assert '<div class="x-vs">' in html
    assert '<div class="x-vs-col"><h4>现状</h4><ul>' in html
    assert '<div class="x-vs-col"><h4>目标</h4><ul>' in html
    assert html.count("<li>") == 4
    assert '<li><strong>慢</strong></li>' in html
    assert '<div class="x-vs-mid"><span>VS</span></div>' in html
    assert html.index("现状") < html.index("x-vs-mid") < html.index("目标")


def test_vs_row_not_starting_with_dash_exits():
    with pytest.raises(SystemExit, match=":::vs 行格式"):
        R.parse_doc_md(":::vs 左 | 右\n左内容 | 右内容\n:::\n")


def test_vs_header_without_two_titles_exits():
    with pytest.raises(SystemExit, match=":::vs 开头格式"):
        R.parse_doc_md(":::vs 只有一个\n- a | b\n:::\n")


# ---------- summary 可视化组件：:::quote ----------

def test_quote_renders_text_and_signature_span():
    md = ":::quote\n一句 **金**句\n续行\n—— 张三\n:::\n"
    html = R.parse_doc_md(md)
    assert '<div class="pullquote">' in html
    assert '一句 <strong>金</strong>句<br>续行' in html
    assert '<span class="who">—— 张三</span>' in html
    # 署名只出现一次，且位于正文之后
    assert html.count('class="who"') == 1
    assert html.index("续行") < html.index('class="who"')


def test_quote_without_text_exits():
    for body in ("", "—— 只有署名\n"):
        with pytest.raises(SystemExit, match=":::quote 块为空"):
            R.parse_doc_md(f":::quote\n{body}:::\n")


def test_quote_with_multiple_signatures_exits():
    with pytest.raises(SystemExit, match="至多一行"):
        R.parse_doc_md(":::quote\n正文\n—— 甲\n—— 乙\n:::\n")


# ---------- 新内容块类型的既有守卫（未闭合 / 嵌套 / minutes 禁用） ----------

def test_new_block_types_unclosed_at_eof_exit():
    for kind in ("stats", "bars", "steps", "quadrant", "vs", "quote"):
        with pytest.raises(SystemExit, match="未闭合"):
            R.parse_doc_md(f"## 章\n\n:::{kind}\na | b\n")


def test_new_block_types_cannot_nest_inside_card():
    for inner in (":::stats", ":::bars", ":::steps", ":::quadrant", ":::vs 左 | 右", ":::quote"):
        with pytest.raises(SystemExit, match="嵌套"):
            R.parse_doc_md(f":::card 外卡\n{inner}\n:::\n")


def test_minutes_layout_rejects_every_new_block_type():
    tpl = "<!--#CHAPTER--><!--#ENTRY-->{{SPEAKER}}<!--/ENTRY--><!--/CHAPTER-->"
    openers = (":::card 卡", ":::mind 图", ":::stats", ":::bars",
               ":::steps", ":::quadrant", ":::vs 左 | 右", ":::quote")
    for opener in openers:
        md = ("# t\n\n---\n\n## 一、章\n\n**甲** 00:00:01\n\n大家好\n\n"
              f"{opener}\n1 | x\n:::\n")
        with pytest.raises(SystemExit, match="仅 summary 版式支持"):
            R.render_minutes(md, tpl)


# ---------- summary 头部剥离（meta 由模板头部承接，正文不重复渲染） ----------

def test_parse_doc_strips_summary_head_and_renders_body_blocks():
    # 前段全是 # 标题 / > meta 行 → 整段剥离；正文从 ## 起，卡片照常渲染
    md = ("# 路演访谈总结\n\n"
          "> 会议时间：2026-11-16 · 时长 1:00:00\n"
          "> 发言人：张三、李四\n\n"
          "---\n\n"
          "## 核心结论\n\n"
          ":::card 要点\n- 关键 **点**\n:::\n\n"
          "正文段。\n")
    html = R.parse_doc_md(md)
    # 头部整体不进正文：无 h1、无 meta 引用块、无分隔线
    assert "<h1" not in html and "<blockquote" not in html and "<hr" not in html
    assert "会议时间" not in html and "2026-11-16" not in html
    assert "<h2>核心结论</h2>" in html
    assert '<div class="ir-card-title">要点</div>' in html
    assert "<li>关键 <strong>点</strong></li>" in html
    assert "<p>正文段。</p>" in html
    assert html.index("<h2>核心结论</h2>") < html.index('class="ir-card"') < html.index("<p>正文段。</p>")


def test_parse_doc_strips_meta_line_meeting_time_from_body():
    html = R.parse_doc_md("# 总结\n\n> 会议时间：2026-11-16 · 时长 1:00:00\n\n---\n\n正文段。\n")
    assert "会议时间" not in html
    assert "2026-11-16" not in html and "时长" not in html
    assert "<p>正文段。</p>" in html


def test_parse_doc_keeps_head_and_hr_when_front_block_has_plain_body():
    # 前段混入正文行（- x / text）：不算标题/meta 区 → 不剥离，--- 照常输出分隔线
    html = R.parse_doc_md("# T\n\n## S\n\n- x\n\n> q\n\ntext **b**\n\n---\n")
    assert "<h1>T</h1>" in html and "<h2>S</h2>" in html and "<li>x</li>" in html
    assert "<blockquote>\n<p>q</p>\n</blockquote>" in html
    assert "<p>text <strong>b</strong></p>" in html
    assert "<hr>" in html


def test_parse_doc_without_separator_renders_h1_and_body():
    # 无 --- 分界：整个 src 原样渲染，h1 照出（由模板 CSS 隐藏防重复）
    html = R.parse_doc_md("# 标题\n\n正文一段\n")
    assert "<h1>标题</h1>" in html
    assert "<p>正文一段</p>" in html


def test_parse_doc_mixed_meta_and_body_before_hr_is_not_stripped():
    # > meta 行之后紧跟正文行再 ---：只要有正文行混入即不剥离
    md = ("# 总结\n\n"
          "> 会议时间：2026-11-16\n\n"
          "先行正文\n\n"
          "---\n\n"
          "## 后段\n\n"
          "后续正文\n")
    html = R.parse_doc_md(md)
    assert "<h1>总结</h1>" in html
    assert "会议时间" in html and "<blockquote" in html
    assert "<hr>" in html
    assert "<p>先行正文</p>" in html and "<p>后续正文</p>" in html
    assert html.index("<hr>") < html.index("<h2>后段</h2>")


def test_render_doc_meta_panel_holds_meta_without_duplicating_in_body():
    # 端到端：meta 只出现在 .meta-panel，正文不再重复渲染 meta 引用块
    tdir = Path(__file__).resolve().parent.parent / "reference" / "templates"
    tpl = (tdir / "clean-doc" / "summary.html").read_text(encoding="utf-8")
    md = ("# 阶段性总结\n\n"
          "> 会议时间：2026-11-16 · 时长 1:00:00\n"
          "> 发言人：张三、李四\n\n"
          "---\n\n"
          "## 关键数据\n\n"
          ":::stats\n42 | **位**学员 | 覆盖 3 城\n:::\n\n"
          "正文段。\n")
    out = R.render_doc(md, tpl)
    assert '<div class="meta-panel">2026-11-16（时长 1:00:00） · 张三、李四</div>' in out
    # 页脚改为真实日期承接（{{DATE}}）后，日期出现 2 次：meta-panel + 页脚
    assert out.count("2026-11-16") == 2 and out.count("张三、李四") == 1
    assert "会议时间" not in out and "<blockquote" not in out
    assert '<h1 class="doc-title">阶段性总结</h1>' in out and "<h1>阶段性总结" not in out
    assert '<div class="x-stats">' in out and '<div class="num">42</div>' in out
    assert "本页由会议实录整理生成 · 2026-11-16" in out  # 页脚不再出现"飞书妙记"与 2026-XX-XX 占位
    assert "飞书" not in out
    assert "{{" not in out


def test_parse_doc_strips_crlf_head_without_leaking_meta():
    # CRLF 输入同样按 --- 切分：头部整段剥离，meta 不进正文，也不残留 \r
    md = ("# 总结\r\n\r\n"
          "> 会议时间：2026-11-16 · 时长 1:00:00\r\n\r\n"
          "---\r\n\r\n"
          "正文段。\r\n")
    html = R.parse_doc_md(md)
    assert "会议时间" not in html and "2026-11-16" not in html
    assert "<h1" not in html and "<blockquote" not in html and "<hr" not in html
    assert "<p>正文段。</p>" in html
    assert "\r" not in html


def test_parse_doc_strips_crlf_head_and_renders_stats_block():
    # CRLF 头部剥离后，正文 :::stats 与普通段落照常混排渲染
    md = ("# 阶段性总结\r\n\r\n"
          "> 会议时间：2026-11-16 · 时长 1:00:00\r\n"
          "> 发言人：张三、李四\r\n\r\n"
          "---\r\n\r\n"
          "## 关键数据\r\n\r\n"
          ":::stats\r\n42 | **位**学员 | 覆盖 3 城\r\n:::\r\n\r\n"
          "正文段。\r\n")
    html = R.parse_doc_md(md)
    assert "会议时间" not in html and "2026-11-16" not in html and "张三、李四" not in html
    assert "<hr" not in html
    assert "<h2>关键数据</h2>" in html
    assert '<div class="x-stats">' in html
    assert '<div class="num">42</div>' in html
    assert "<strong>位</strong>学员<br>覆盖 3 城" in html
    assert "<p>正文段。</p>" in html
    assert html.index("<h2>关键数据</h2>") < html.index('class="x-stats"') < html.index("<p>正文段。</p>")


def test_parse_doc_keeps_hashtag_line_and_hr_in_front_block():
    # "#标签行"（# 后无空格）不是标题行 → 前段不剥离，--- 输出 <hr>，前后内容全保留
    md = "# 总结\n\n#标签行\n\n---\n\n正文段。\n"
    html = R.parse_doc_md(md)
    assert "<h1>总结</h1>" in html
    assert "<p>#标签行</p>" in html
    assert "<hr>" in html
    assert "<p>正文段。</p>" in html
    assert html.index("<p>#标签行</p>") < html.index("<hr>") < html.index("<p>正文段。</p>")


def test_parse_doc_renders_second_hr_in_body_after_head_stripped():
    # 头部剥离只消费第一个 ---；正文里的第二个 --- 仍作为分隔线输出
    md = ("# T\n\n"
          "> 会议时间：2026-11-16\n\n"
          "---\n\n"
          "正文一。\n\n"
          "---\n\n"
          "正文二。\n")
    html = R.parse_doc_md(md)
    assert "会议时间" not in html
    assert html.count("<hr>") == 1
    assert "<p>正文一。</p>" in html and "<p>正文二。</p>" in html
    assert html.index("<p>正文一。</p>") < html.index("<hr>") < html.index("<p>正文二。</p>")


def test_parse_doc_leading_hr_is_rendered_not_stripped():
    # --- 位于 src 首行（前段为空）→ 不剥离，首行输出 <hr>，后续照常渲染
    md = "---\n\n## 后段\n\n正文段。\n"
    html = R.parse_doc_md(md)
    assert html.startswith("<hr>")
    assert "<h2>后段</h2>" in html
    assert "<p>正文段。</p>" in html
    assert html.index("<hr>") < html.index("<h2>后段</h2>") < html.index("<p>正文段。</p>")


def test_parse_doc_blank_prefix_before_hr_is_not_stripped():
    # 前段只有空行时切分出的 head_lines 为空 → 不剥离（空 head 不得当标题区），<hr> 保留
    md = "\n---\n\n## 后段\n\n正文段。\n"
    html = R.parse_doc_md(md)
    assert html.startswith("<hr>")
    assert "<h2>后段</h2>" in html and "<p>正文段。</p>" in html
    assert html.index("<hr>") < html.index("<h2>后段</h2>")


# ---------- summary 三级标题：### → <h3> ----------

def test_parse_doc_h3_renders_heading_escapes_and_bold():
    # ### 分支在 ## 之前：内容走 md_inline（先 escape 再 **x** → strong）
    html = R.parse_doc_md("### 小标题 **粗** <script>alert(1)</script>\n")
    assert html == "<h3>小标题 <strong>粗</strong> &lt;script&gt;alert(1)&lt;/script&gt;</h3>"
    assert "<script>" not in html


def test_parse_doc_h3_and_h2_keep_source_order():
    md = "## 章一\n\n正文甲\n\n### 子标题\n\n正文乙\n\n## 章二\n"
    html = R.parse_doc_md(md)
    assert "<h2>章一</h2>" in html and "<h3>子标题</h3>" in html and "<h2>章二</h2>" in html
    assert html.index("<h2>章一</h2>") < html.index("<h3>子标题</h3>") < html.index("<h2>章二</h2>")
    assert html.index("<p>正文甲</p>") < html.index("<h3>子标题</h3>")
    assert html.index("<h3>子标题</h3>") < html.index("<p>正文乙</p>")


def test_parse_doc_h4_stays_plain_paragraph():
    # #### 及更深层级不识别：整行按普通段落原样文本输出
    html = R.parse_doc_md("#### 深层标题\n\n正文\n")
    assert "<h3>" not in html
    assert "<p>#### 深层标题</p>" in html
    assert html.index("<p>#### 深层标题</p>") < html.index("<p>正文</p>")


def test_parse_doc_h3_crlf_line_renders_without_carriage_return():
    # CRLF 输入：splitlines + strip 吃掉 \r，h3 标签内不残留 \r
    html = R.parse_doc_md("## 章\r\n\r\n### 小标题\r\n\r\n正文段。\r\n")
    assert "<h3>小标题</h3>" in html
    assert "\r" not in html
    assert html.index("<h2>章</h2>") < html.index("<h3>小标题</h3>") < html.index("<p>正文段。</p>")


def test_render_doc_end_to_end_h3_with_clean_doc_summary_template():
    tdir = Path(__file__).resolve().parent.parent / "reference" / "templates"
    tpl = (tdir / "clean-doc" / "summary.html").read_text(encoding="utf-8")
    md = ("# 阶段性总结\n\n"
          "> 会议时间：2026-11-16 · 时长 1:00:00\n"
          "> 发言人：张三\n\n"
          "---\n\n"
          "## 核心结论\n\n"
          "### 案例警示\n\n"
          "正文段。\n")
    out = R.render_doc(md, tpl)
    assert "<h3>案例警示</h3>" in out
    assert "{{" not in out and "IF:" not in out
    assert out.index("<h2>核心结论</h2>") < out.index("<h3>案例警示</h3>") < out.index("<p>正文段。</p>")
