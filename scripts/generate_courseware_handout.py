# -*- coding: utf-8 -*-
"""make_lecture_handout3.py —— 图文讲义（实录原文版）：课件页组 + 对应实录原文段落。
文字取自《会议实录.md》原始段落（未润色），按时间边界分配到课件页组；
纯标点段（识别失败）与问答/收尾段（02:34:47 之后）不收录。
在课程文件夹执行：python E:/个人/集团培训/_tools/make_lecture_handout3.py
"""
import re
import sys
from pathlib import Path

COURSE = Path(r"E:\个人\集团培训\2026-11-16 中国证券期货市场运行与金控集团风险管理-斯文")

# (页码列表, 页组标题, 起始秒, 结束秒)  —— 结束秒为下一组起点
GROUPS = [
    ([1, 2, 3], "开场与课程结构", 0, 146),
    ([4, 5, 6, 7, 8, 9], "股票市场画像与估值（市值 / 板块 / PE / PB / 增退与成交）", 146, 545),
    ([10, 11, 12, 13], "股票市场监管政策解读（程序化整改 / 长钱长投 / 跨境 / 科创板包容）", 545, 780),
    ([14], "SFISF 互换便利与回购增持再贷款", 780, 933),
    ([15], "A股运行逻辑五端与风险传导路径", 933, 1345),
    ([16, 17], "股票风险因子与风险限额", 1345, 1665),
    ([18, 19, 20, 21], "债券市场画像与品种结构", 1665, 1932),
    ([22, 23], "债市监管政策解读", 1932, 2050),
    ([24], "BNSF 设立与上清所规则修订", 2050, 2172),
    ([25, 26], "BNSF 与 SFISF 对比、操作链条解读", 2172, 2341),
    ([27, 28], "债市运行链路与利率框架转型", 2341, 2731),
    ([29], "债券风险因子与限额", 2731, 2996),
    ([30, 31, 32, 33, 34], "衍生品市场分类与画像", 2996, 3591),
    ([35, 36, 37, 38], "衍生品监管政策解读", 3591, 4109),
    ([40, 41], "场内与场外运行逻辑", 4109, 4528),
    ([42, 43, 44, 45], "衍生品风险因子与限额", 4528, 5145),
    ([46], "双驱动承上启下", 5145, 5281),
    ([47, 48, 49], "政策脉络与新形势三性", 5745, 6016),
    ([50, 51, 52], "宏观风险矩阵与流动性三层传导", 6016, 6308),
    ([53], "宏观风险量化模型工具箱", 6308, 6460),
    ([54], "GDP 增速高频跟踪模型", 6460, 6617),
    ([55], "库存周期模型", 6617, 6749),
    ([56], "风险偏好指数 RAI", 6749, 6808),
    ([57], "国别风险模型", 6808, 7051),
    ([58], "风险时钟", 7051, 7173),
    ([59, 60], "宏观指标与分级预警", 7173, 7268),
    ([61, 62], "压测定位：四问五用途", 7268, 7435),
    ([63], "方法谱系", 7435, 7672),
    ([64, 65, 66, 67], "监管要求与四共性一空白", 7672, 7848),
    ([68, 69, 70, 71], "四步链路总览与因子传导", 7848, 8133),
    ([72, 73, 74], "QVAR 选型与手推实例", 8133, 8476),
    ([75, 76], "损益计量与三档汇总", 8476, 8603),
    ([77, 78, 79], "自然语言驱动链路", 8603, 8720),
    ([80, 81, 82], "对话情景 / 实测 / 人工确认", 8720, 9008),
    ([83, 84, 85, 86], "三大挑战与应对", 9008, 9287),
]

PURE_PUNCT = re.compile(r"^[，。、；：？！“”‘’（）《》—…·\s,.:;?!()\[\]\-]+$")


def load_paras():
    """《会议实录.md》→ [(秒, 文本)]，跳过纯标点段。"""
    t = (COURSE / "会议实录.md").read_text(encoding="utf-8")
    body = t.split("\n---\n", 1)[1]
    out = []
    cur = None
    for line in body.splitlines():
        m = re.match(r"^\*\*[^*]+\*\*\s*(\d{1,2}):(\d{2}):(\d{2})", line.strip())
        if m:
            cur = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3))
            continue
        s = line.strip()
        if cur is None or not s or PURE_PUNCT.match(s):
            continue
        out.append((cur, s))
    return out


def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


HEAD = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>图文讲义 · 实录原文版 · 中国证券期货市场运行与金控集团风险管理</title>
<style>
:root{--ink:#26282e;--line:#e5e7eb;--navy:#374151;--gold:#6B7280;}
*{box-sizing:border-box;margin:0;padding:0}
body{background:#f6f6f4;color:var(--ink);font:15px/1.85 -apple-system,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif}
.page{max-width:960px;margin:0 auto;padding:36px 20px 60px}
.head-kicker{font-size:11px;letter-spacing:4px;color:var(--gold);font-weight:700;margin-bottom:8px}
h1{font-size:24px;color:var(--navy);padding-bottom:12px;border-bottom:2px solid var(--navy);margin-bottom:8px}
.lede{color:#4b5563;font-size:14px;line-height:1.9;background:#F5F5F4;border-left:3px solid var(--gold);padding:10px 14px;margin:14px 0 8px}
.block{background:#fff;border:1px solid var(--line);border-radius:6px;padding:14px 16px;margin:18px 0}
.pages{font-size:12.5px;color:#6b7280;margin-bottom:8px}
.pages .tm{color:#b0a98f}
.imgs{display:grid;gap:12px;grid-template-columns:repeat(2,1fr);margin-bottom:10px}
.slide img{width:100%;display:block;border:1px solid var(--line);border-radius:4px}
.slide figcaption{font-size:11.5px;color:#9ca3af;text-align:right;margin-top:2px}
.txt{background:#FAFAF9;border-left:3px solid var(--navy);padding:12px 16px;font-size:14.5px;line-height:1.9}
.txt p{margin:8px 0}
@media print{body{background:#fff}.page{max-width:none;padding:0}.head-kicker{display:none}.block{border:none;border-top:2px solid #ddd;border-radius:0;margin:0;padding:10px 8px}.imgs{gap:10px}.txt{font-size:12.5px}}
</style>
</head>
<body>
<div class="page">
  <div class="head-kicker">ILLUSTRATED HANDOUT · 实录原文版</div>
  <h1>中国证券期货市场运行与金控集团风险管理 · 图文讲义</h1>
  <div class="lede">本版文字为<b>实录原文段落</b>（未润色，保留口语原貌），按时间边界对应到课件页组；识别失败段与问答环节未收录。页码标签同时标注该组对应的实录时间范围，便于回听定位。</div>
</div>
"""

FOOT = """
<div class="page"><div class="lede">—— 图文讲义（实录原文版）正文结束 ——<br>依据：《会议实录.md》原始段落 × 课件 88 页。时间标签为各组对应的实录时间范围。</div></div>
</body>
</html>
"""


def main():
    paras = load_paras()
    parts = []
    for pages, title, t0, t1 in GROUPS:
        raw = [x for (tm, x) in paras if t0 <= tm < t1]
        imgs = "".join(
            f'<figure class="slide"><img src="slides/p{p:02d}.jpg"><figcaption>课件 P{p}</figcaption></figure>'
            for p in pages)
        pg = f"P{pages[0]}" if len(pages) == 1 else f"P{pages[0]}–P{pages[-1]}"
        mm0, ss0 = divmod(t0, 60); hh0, mm0 = divmod(mm0, 60)
        mm1, ss1 = divmod(t1, 60); hh1, mm1 = divmod(mm1, 60)
        span = f"{hh0:02d}:{mm0:02d}:{ss0:02d} – {hh1:02d}:{mm1:02d}:{ss1:02d}"
        ps = "\n".join(f"<p>{esc(x)}</p>" for x in raw) or "<p>（此段无对应实录原文）</p>"
        parts.append(
            f'<section class="block">\n<div class="pages">{pg} · {title} · <span class="tm">{span}</span></div>\n'
            f'<div class="imgs">{imgs}</div>\n<div class="txt">{ps}</div>\n</section>')

    html = HEAD + "\n".join(parts) + FOOT
    out = COURSE / "图文讲义-实录原文版.html"
    out.write_text(html, encoding="utf-8")
    n_para = sum(p.count("<p>") for p in re.findall(r'<div class="txt">.*?</div>', html, re.S))
    print(f"OK 图文讲义-实录原文版.html（{out.stat().st_size // 1024} KB，{len(GROUPS)} 个页组）")


if __name__ == "__main__":
    main()
