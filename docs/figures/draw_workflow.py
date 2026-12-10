"""Draw the Compare Backtests README figure. Python 3; no runtime dependencies.

From the repository root: python docs/figures/draw_workflow.py
The SVG is the master: labels stay editable, and icons are paths, not images.
"""

from pathlib import Path
from xml.etree import ElementTree as ET


OUT = Path(__file__).resolve().parent
INK = "#273833"
WIRE = "#495b54"
MUTED = "#465b56"
GREEN, GREEN_FILL, GREEN_LINE = "#43684e", "#edf3e8", "#92aa87"
BLUE, BLUE_FILL, BLUE_LINE = "#3b6477", "#eaf1f5", "#92aab7"
RUST, CLAY = "#924d37", "#f1d8c9"
PAPER = "#ffffff"
FONT = "Arial, 'Microsoft YaHei', 'Noto Sans CJK SC', 'PingFang SC', sans-serif"

COPY = {
    "zh-CN": {
        "title": "Compare Backtests：从已有回测到下一次试验",
        "desc": "原引擎导出回测，先确认样本、日期和费用可比。上路：对照修改前后原失败项，或比较单独实测的 A+B 与较好的单项，记录改善与代价。下路：利用共同日期的逐日盈亏识别相似或互补的候选；证据不足便暂缓。只有建议合测的一对才沿虚线回原引擎，取得真实组合结果后再来比较。",
        "engine": "原回测引擎", "export": "导出", "match": "对齐回测口径",
        "settings": "样本 · 日期 · 费用", "measured": "按原目标复核实测结果",
        "repair": "原失败项修好了吗？", "blend": "组合比单独的 A 和 B 都好吗？",
        "record": "记录改善与代价", "family1": "新家族与旧版改进分列",
        "queue": "筛选待测候选", "pnl": "逐日盈亏",
        "shared": "按共同日期比较盈亏", "roles": "合测还要有互补理由",
        "keep": "走势雷同：留代表", "defer": "证据不足：暂不判断",
        "joint": "低相关且互补：建议合测", "loop": "回原引擎实测 A+B",
    },
    "en": {
        "title": "Compare Backtests: from recorded runs to the next trial",
        "desc": "Export runs from your backtester and match the sample, dates and costs. For a recorded revision, check the original failure; for a measured blend, compare A+B with the better leg. Record gains and trade-offs. Separately, compare candidates on shared daily P&L observations. Keep a representative where warranted, defer when evidence is missing, and send eligible complementary pairs back to your own engine. The dashed path is a proposed test, not a measured result.",
        "engine": "Backtester", "export": "Export", "match": "Match runs",
        "settings": "Sample · dates · costs", "measured": "Review against the stated target",
        "repair": "Was the original failure fixed?", "blend": "Did A+B beat the better leg?",
        "record": "Report gains and costs", "family1": "New families  /  improved versions",
        "queue": "Choose the next test", "pnl": "Daily P&L",
        "shared": "Compare on shared dates", "roles": "For pairs, check why the legs fit",
        "keep": "Near copies: keep one", "defer": "Too little evidence: defer",
        "joint": "Low correlation + fit: test the pair",
        "loop": "Test A+B in your own engine",
    },
}


def el(p, tag, **attrs):
    return ET.SubElement(p, tag, {k.replace("_", "-"): str(v) for k, v in attrs.items()})


def path(p, d, *, stroke=INK, fill="none", width=1.8, **extra):
    return el(p, "path", d=d, stroke=stroke, fill=fill, stroke_width=width,
              stroke_linejoin="round", stroke_linecap="round", **extra)


def rect(p, x, y, w, h, *, fill=PAPER, stroke="none", width=1.4, r=0):
    return el(p, "rect", x=x, y=y, width=w, height=h, rx=r, fill=fill, stroke=stroke,
              stroke_width=width)


def dot(p, x, y, r=2.7, fill=WIRE):
    return el(p, "circle", cx=x, cy=y, r=r, fill=fill)


def label(p, x, y, s, *, size=18, color=INK, weight=400, align="start"):
    t = el(p, "text", x=x, y=y, font_family=FONT, font_size=size,
           font_weight=weight, fill=color, text_anchor=align)
    t.text = s
    return t


def arrow(p, d, *, warm=False, thin=False):
    c, marker = (RUST, "return") if warm else (WIRE, "ink")
    attrs = {"stroke_dasharray": "6.5 5.5"} if warm else {}
    return path(p, d, stroke=c, width=1.45 if thin else 1.9,
                marker_end=f"url(#{marker})", **attrs)


def group(p, name, x=0, y=0, scale=1):
    return el(p, "g", id=name, transform=f"translate({x} {y}) scale({scale})")


def panel(p, x, y, w, h, title, face, edge, fg, tag_width):
    # Open-topped title strip, like a labelled enclosure on a modelling diagram.
    rect(p, x, y+7, w, h-7, fill=face, stroke=edge, width=1.45, r=4)
    rect(p, x+13, y, tag_width, 19, fill=PAPER)
    path(p, f"M{x+17} {y+3}v12", stroke=fg, width=3)
    label(p, x+26, y+14.5, title, size=19.5, color=fg, weight=700)


def backtester(p):
    # A price-series monitor, with an actual exported record behind it.
    g = group(p, "external-engine", 30, 163)
    path(g, "M45 8h18l8 8v30H45z", fill="#eef1ef", stroke=WIRE, width=1.5)
    path(g, "M63 8v8h8M52 23h11m-11 6h9", stroke=WIRE, width=1.35)
    rect(g, 4, 19, 55, 38, stroke=INK, width=2.15, r=2.7)
    rect(g, 8, 23, 47, 26, fill=GREEN_FILL)
    path(g, "M12 41l7-4 6 3 5-9 7 2 7-6 6 2", stroke=GREEN, width=2.2)
    path(g, "M4 50h55m-28 7-2 8m-8 1h24m-8-9 2 8", stroke=INK, width=1.9)


def comparable_runs(p):
    # Rows aligned across the two records correspond to the same test conditions.
    g = group(p, "matched-runs", 183, 172)
    path(g, "M6 5h34l7 7v32H6z", fill="#e1e9e0", stroke=WIRE, width=1.6)
    path(g, "M14 12h37l8 8v33H14z", fill=PAPER, width=1.9)
    path(g, "M51 12v8h8M22 25h23", stroke=WIRE, width=1.45)
    for y in (32, 40, 46):
        path(g, f"M22 {y}h8m5 0h15", stroke=GREEN, width=1.7)
    dot(g, 9, 32, 2, GREEN); dot(g, 9, 40, 2, GREEN)


def sheet(p, x, y, s, *, bg=PAPER, stroke=GREEN, w=29):
    # A folded corner denotes a saved result, including the separately run A+B.
    g = el(p, "g", transform=f"translate({x} {y})")
    path(g, f"M0 0h{w-6}l6 6v22H0z", stroke=stroke, fill=bg, width=1.6)
    path(g, f"M{w-6} 0v6h6", stroke=stroke, width=1.2)
    label(g, w/2, 21, s, size=13, weight=700, align="middle", color=INK)


def experiments(p):
    g = group(p, "measured-records")
    sheet(g, 323, 63, "A")
    arrow(g, "M359 78h23", thin=True)
    sheet(g, 391, 63, "A′", bg="#dce9d4", w=33)
    sheet(g, 320, 124, "A")
    sheet(g, 320, 158, "B")
    path(g, "M354 138h13v34h-13", stroke=WIRE, width=1.45)
    arrow(g, "M367 155h18", thin=True)
    sheet(g, 392, 141, "A+B", bg="#dce9d4", w=40)


def report_icon(p):
    g = group(p, "review-report", 773, 86)
    path(g, "M0 5h29l8 8v40H0z", fill="#f1f5ed", stroke=GREEN, width=1.8)
    path(g, "M5 0h32l8 8v40H5z", fill=PAPER, width=1.9)
    path(g, "M37 0v8h8M13 13h21m-21 5h16", stroke=GREEN, width=1.35)
    path(g, "M14 25v14m5-13h14v4H19z", fill="#b4cba9", stroke=GREEN, width=1.25)
    path(g, "M19 35h9v4h-9z", fill=CLAY, stroke=RUST, width=1.25)


def pnl(p):
    g = group(p, "pnl-on-common-dates", 323, 298)
    for x in (19, 39, 59):
        path(g, f"M{x} 1v41", stroke="#b1c3cb", width=1,
             stroke_dasharray="2 3")
    path(g, "M1 0v43h79", stroke=BLUE, width=1.5)
    path(g, "M3 32l11-6 9 3 10-12 8 3 10-11 8 4 16-7", stroke=BLUE, width=2.2)
    path(g, "M3 20l11 7 9-7 10 3 8-11 10 7 8-4 16 8", stroke=RUST, width=1.9,
         stroke_dasharray="5 3")


def outcome_symbol(p, kind, x, y):
    g = group(p, f"outcome-{kind}", x, y)
    if kind == "keep":
        path(g, "M1 5h17v22H1z", fill="#e5ece3", stroke=GREEN, width=1.3)
        path(g, "M6 2h17v22H6z", fill="#eaf0e7", stroke=GREEN, width=1.3)
        path(g, "M11 0h17v21H11z", fill=PAPER, stroke=INK, width=1.65)
        path(g, "M14 11l3 3 7-7", stroke=GREEN, width=1.8)
    elif kind == "defer":
        path(g, "M1 0v23h28", stroke=BLUE, width=1.4)
        dot(g, 6, 17, 1.9, BLUE); dot(g, 13, 14, 1.9, BLUE)
        path(g, "M17 13l10-5", stroke=BLUE, width=1.35, stroke_dasharray="1 4")
    else:
        # Two incoming trials feeding an empty (unmeasured) result slot.
        rect(g, 0, 1, 7, 7, fill="#e3ebd9", stroke=GREEN, width=1.4)
        rect(g, 0, 18, 7, 7, fill="#deebf1", stroke=BLUE, width=1.4)
        path(g, "M8 4.5h4v17H8m4-8.5h5", stroke=RUST, width=1.5)
        path(g, "M18 7h13v12H18z", stroke=RUST, width=1.6, stroke_dasharray="2.5 2.5")


def build(lang):
    c = COPY[lang]; en = lang == "en"
    s = ET.Element("svg", {"xmlns": "http://www.w3.org/2000/svg",
                   "width": "1100", "height": "448", "viewBox": "0 0 1100 448",
                   "role": "img", "aria-labelledby": "title desc", "xml:lang": lang})
    el(s, "title", id="title").text = c["title"]
    el(s, "desc", id="desc").text = c["desc"]
    defs = el(s, "defs")
    for name, color in (("ink", WIRE), ("return", RUST)):
        m = el(defs, "marker", id=name, markerWidth=8, markerHeight=8,
               refX=7, refY=4, orient="auto", markerUnits="userSpaceOnUse")
        path(m, "M0 0l8 4-8 4 2-4z", fill=color, stroke="none")
    rect(s, 0, 0, 1100, 448, fill=PAPER)

    panel(s, 297, 24, 426, 176, c["measured"], GREEN_FILL, GREEN_LINE, GREEN, 325 if en else 225)
    panel(s, 297, 262, 426, 117, c["queue"], BLUE_FILL, BLUE_LINE, BLUE, 213 if en else 145)
    # The shared junction feeds either analysis; these are not successive steps.
    arrow(s, "M108 201H172")
    path(s, "M248 201h33M281 107v217", stroke=WIRE, width=1.9)
    arrow(s, "M281 107h16"); arrow(s, "M281 324h16")
    dot(s, 281, 201)
    backtester(s); comparable_runs(s)
    label(s, 140, 190, c["export"], size=15, color=MUTED, align="middle")
    label(s, 73, 251, c["engine"], size=18, weight=700, align="middle")
    label(s, 202, 251, c["match"], size=17.3, weight=700, align="middle")
    label(s, 202, 274, c["settings"], size=14.3, color=MUTED, align="middle")

    experiments(s)
    arrow(s, "M437 78h24", thin=True); arrow(s, "M437 155h24", thin=True)
    label(s, 474, 84, c["repair"], size=16.7 if en else 19)
    label(s, 474, 160, c["blend"], size=16.7 if en else 17.1)
    arrow(s, "M723 111h36")
    report_icon(s)
    label(s, 831, 110, c["record"], size=20, weight=700)
    label(s, 831, 137, c["family1"], size=15.2, color=MUTED)

    pnl(s)
    label(s, 361, 365, c["pnl"], size=15.5, color=BLUE, align="middle")
    arrow(s, "M413 322h37", thin=True)
    label(s, 465, 321, c["shared"], size=18.1 if en else 19, weight=700)
    label(s, 465, 347, c["roles"], size=15.4, color=MUTED)
    path(s, "M723 324h24M747 274v101", stroke=WIRE, width=1.7)
    for kind, y in (("keep", 274), ("defer", 324), ("joint", 375)):
        arrow(s, f"M747 {y}h20", thin=True)
        outcome_symbol(s, kind, 779, y-12)
        label(s, 826, y+6, c[kind], size=(16 if en and kind == "joint" else 17.1) if en else 18,
              color=RUST if kind == "joint" else INK, weight=700 if kind == "joint" else 400)
    dot(s, 747, 324)
    # This one branch alone returns to the external engine; no automatic backtest.
    arrow(s, "M803 385v30H12V201h16", warm=True)
    label(s, 497, 408, c["loop"], size=15.3, color=RUST, align="middle")
    ET.indent(s, space="  ")
    return ET.tostring(s, encoding="utf-8", xml_declaration=True)


if __name__ == "__main__":
    for lang in COPY:
        (OUT / f"workflow.{lang}.svg").write_bytes(build(lang))
