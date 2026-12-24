"""8-page, text-rich deck: 4-step workflow + results.

Usage: python make_deck_v4.py cn|en
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
FIG = ROOT / "figures"
OUT = ROOT / "outputs"
R = json.loads((OUT / "results.json").read_text(encoding="utf-8"))
EDA = R["eda"]
PROF = {p["label"]: p for p in R["clustering"]["profiles"]}

LANG = sys.argv[1] if len(sys.argv) > 1 else "cn"
CN = LANG == "cn"


def t(cn: str, en: str) -> str:
    return cn if CN else en


W, H = 13.333, 7.5
NAVY = RGBColor(0x16, 0x32, 0x4F)
INK = RGBColor(0x22, 0x2E, 0x3A)
TEAL = RGBColor(0x2A, 0x7F, 0x6F)
CORAL = RGBColor(0xC4, 0x5B, 0x4A)
MUTED = RGBColor(0x6B, 0x77, 0x85)
LIGHT = RGBColor(0xF2, 0xF5, 0xF3)
TINT = RGBColor(0xEA, 0xF2, 0xEF)
HAIR = RGBColor(0xDD, 0xE4, 0xE8)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
FONT = "Microsoft YaHei" if CN else "Segoe UI"

prs = Presentation()
prs.slide_width = Inches(W)
prs.slide_height = Inches(H)
BLANK = prs.slide_layouts[6]
TOTAL = 8


def clean(shape):
    el = shape._element
    style = el.find(qn("p:style"))
    if style is not None:
        el.remove(style)


def textbox(slide, x, y, w, h):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = 0
    tf.margin_right = 0
    tf.margin_top = 0
    tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.TOP
    tf.paragraphs[0].text = ""
    return tf


def style(run, size, color, bold=False):
    run.font.size = Pt(size)
    run.font.color.rgb = color
    run.font.bold = bold
    run.font.name = FONT
    rPr = run.font._rPr
    if CN:
        from lxml import etree
        ea = rPr.find(qn("a:ea"))
        if ea is None:
            ea = etree.SubElement(rPr, qn("a:ea"))
        ea.set("typeface", FONT)


def para(tf, first=False, space_after=0, line=1.2, align=PP_ALIGN.LEFT):
    p = tf.paragraphs[0] if first else tf.add_paragraph()
    p.space_after = Pt(space_after)
    p.line_spacing = line
    p.alignment = align
    return p


def add_run(p, text, size, color, bold=False):
    r = p.add_run()
    r.text = text
    style(r, size, color, bold)
    return r


def rect(slide, x, y, w, h, fill=None, line=None, radius=None, line_w=0.75):
    shp = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE,
        Inches(x), Inches(y), Inches(w), Inches(h))
    if radius:
        shp.adjustments[0] = radius
    if fill is None:
        shp.fill.background()
    else:
        shp.fill.solid()
        shp.fill.fore_color.rgb = fill
    if line is None:
        shp.line.fill.background()
    else:
        shp.line.color.rgb = line
        shp.line.width = Pt(line_w)
    shp.shadow.inherit = False
    shp.text_frame.text = ""
    clean(shp)
    return shp


def hline(slide, y, x0=0.72, x1=12.61, color=HAIR):
    ln = slide.shapes.add_connector(1, Inches(x0), Inches(y), Inches(x1), Inches(y))
    ln.line.color.rgb = color
    ln.line.width = Pt(0.75)
    clean(ln)


def picture(slide, name, x, y, w=None, h=None):
    path = FIG / name
    iw, ih = Image.open(path).size
    if w is None:
        w = h * iw / ih
    if h is None:
        h = w * ih / iw
    slide.shapes.add_picture(str(path), Inches(x), Inches(y), Inches(w), Inches(h))


STAGES_CN = ["数据", "算法", "实验", "评估"]
STAGES_EN = ["Data", "Algorithms", "Experiments", "Evaluation"]


def nav(slide, active):
    stages = STAGES_CN if CN else STAGES_EN
    x = 0.72
    for i, name in enumerate(stages):
        wd = min(0.30 * len(name) + 0.55, 2.05)
        if active == i:
            rect(slide, x - 0.12, 0.3, wd, 0.34, fill=TINT, radius=0.18)
        tf = textbox(slide, x, 0.34, wd, 0.3)
        add_run(para(tf, first=True), name, 11,
                TEAL if active == i else MUTED, bold=(active == i))
        x += wd + 0.04
        if i < len(stages) - 1:
            tf = textbox(slide, x, 0.34, 0.28, 0.3)
            add_run(para(tf, first=True), "\u2192", 11, MUTED)
            x += 0.28


def head(slide, kicker, claim, size=27):
    tf = textbox(slide, 0.72, 0.88, 11.9, 0.3)
    add_run(para(tf, first=True), kicker, 11, MUTED)
    tf = textbox(slide, 0.72, 1.2, 12.0, 1.0)
    add_run(para(tf, first=True, line=1.1), claim, size, NAVY, bold=True)


def bullets(slide, x, y, w, items, size=13, gap=9, color=INK):
    tf = textbox(slide, x, y, w, 3.8)
    for i, item in enumerate(items):
        p = para(tf, first=(i == 0), space_after=gap, line=1.32)
        pPr = p._p.get_or_add_pPr()
        pPr.set("marL", str(int(Inches(0.24))))
        pPr.set("indent", str(int(-Inches(0.24))))
        buClr = pPr.makeelement(qn("a:buClr"), {})
        srgb = buClr.makeelement(qn("a:srgbClr"), {"val": str(TEAL)})
        buClr.append(srgb)
        pPr.append(buClr)
        pPr.append(pPr.makeelement(qn("a:buFont"), {"typeface": "Arial"}))
        pPr.append(pPr.makeelement(qn("a:buChar"), {"char": "\u2022"}))
        if isinstance(item, tuple):
            add_run(p, item[0], size, NAVY, bold=True)
            add_run(p, item[1], size, color)
        else:
            add_run(p, item, size, color)


def bottom(slide, label, text, page):
    hline(slide, 6.7)
    tf = textbox(slide, 0.72, 6.82, 1.2, 0.3)
    add_run(para(tf, first=True), label, 10, NAVY, bold=True)
    tf = textbox(slide, 1.95, 6.82, 10.0, 0.3)
    add_run(para(tf, first=True), text, 10, MUTED)
    tf = textbox(slide, 12.0, 7.14, 0.62, 0.25)
    add_run(para(tf, first=True, align=PP_ALIGN.RIGHT), f"{page:02d}/{TOTAL}", 9, MUTED)


def card(slide, x, y, w, h):
    rect(slide, x, y, w, h, fill=TINT, radius=0.03)


def big(slide, x, y, number, label, size=26, color=TEAL, w=4.0):
    tf = textbox(slide, x, y, w, 0.55)
    add_run(para(tf, first=True, line=1.0), number, size, color, bold=True)
    tf = textbox(slide, x, y + 0.5, w, 0.3)
    add_run(para(tf, first=True), label, 10, MUTED)


def notes(slide, text):
    slide.notes_slide.notes_text_frame.text = text


# ---------------------------------------------------------------------------
def s1_cover():
    s = prs.slides.add_slide(BLANK)
    rect(s, 0.72, 0.62, 0.62, 0.07, fill=TEAL)
    tf = textbox(s, 0.72, 0.82, 6.0, 0.3)
    add_run(para(tf, first=True), t("机器学习课程汇报", "Machine Learning course project"), 12, MUTED)

    tf = textbox(s, 0.72, 1.45, 8.4, 1.9)
    add_run(para(tf, first=True, line=1.05), t("南京 PM2.5 预测与预警", "Nanjing PM2.5: nowcast and warning"),
            40, NAVY, bold=True)

    tf = textbox(s, 0.75, 2.9, 7.6, 1.0)
    add_run(para(tf, first=True, line=1.3),
            t("一条完整的数据挖掘流水线：数据工程 → 算法实现 → 实验设计 → 评估",
              "A full data-mining pipeline: data, algorithms, experiments, evaluation"), 16, MUTED)

    card(s, 8.85, 1.45, 3.75, 3.3)
    tf = textbox(s, 9.1, 1.65, 3.2, 0.3)
    add_run(para(tf, first=True), t("南京 · 2023–2025", "Nanjing, 2023-2025"), 11, INK)
    tf = textbox(s, 9.1, 1.95, 3.2, 0.8)
    add_run(para(tf, first=True, line=1.0), "25,560", 34, TEAL, bold=True)
    tf = textbox(s, 9.1, 2.7, 3.2, 0.3)
    add_run(para(tf, first=True), t("小时记录 · 1,065 天", "hourly records · 1,065 days"), 11, INK, bold=True)
    hline(s, 3.1, 9.1, 12.35, TEAL)
    tf = textbox(s, 9.1, 3.2, 3.2, 1.2)
    add_run(para(tf, first=True, line=1.35),
            t("7 个模型从零实现\n3 组实验\n1 个独立测试年",
              "7 models from scratch\n3 experiments\n1 holdout year"), 11, MUTED)

    hline(s, 6.55)
    tf = textbox(s, 0.72, 6.75, 8.0, 0.3)
    add_run(para(tf, first=True), t("汇报人 ［姓名］　　学号 ［学号］　　2026 年 12 月",
                                    "Name  [name]     Student ID  [id]     December 2026"), 11.5, INK)
    tf = textbox(s, 11.0, 7.14, 1.6, 0.25)
    add_run(para(tf, first=True, align=PP_ALIGN.RIGHT), f"01/{TOTAL}", 9, MUTED)
    notes(s, t("开场：一条完整流水线，四步都自己做；8 页讲完。", "A full pipeline in eight slides."))


def s2_workflow():
    s = prs.slides.add_slide(BLANK)
    nav(s, None)
    head(s, t("工作流程与评估协议", "Workflow and protocol"),
         t("四步流水线，最后一步保证结果可信", "Four stages; the last one makes the results trustworthy"), 26)
    bullets(s, 0.72, 2.3, 7.3, [
        (t("① 数据工程：", "1 Data: "),
         t("两个接口抓取，按小时对齐，检查缺失，最终 52 维特征。",
           "two APIs, hourly alignment, gap checks, 52 features.")),
        (t("② 算法实现：", "2 Algorithms: "),
         t("CART、随机森林、梯度提升、岭回归、逻辑回归、K-means++、PCA，全部 NumPy 手写，指标也手写。",
           "CART, forest, boosting, ridge, logistic, k-means++, PCA, all hand-written in NumPy.")),
        (t("③ 实验设计：", "3 Experiments: "),
         t("回归两组信息集、分类预测超标、聚类对逐日构成分型，共用同一份特征。",
           "two regression information sets, classification of exceedance, clustering of daily mixes.")),
        (t("④ 评估：", "4 Evaluation: "),
         t("2023–2024 训练，2025 独立测试；正则化与阈值只在训练年最后 10% 上调。",
           "train 2023-24, test 2025; penalties and thresholds tuned on the last 10% only.")),
        (t("为什么按年切分：", "Why split by year: "),
         t("污染过程持续数天，随机划分会把同一次过程同时放进训练和测试，导致高估；按年切分才是真正的“预测未来”。",
           "episodes last days, so a random split leaks them into both sides; splitting by year is a real forecast.")),
    ], size=13, gap=11)

    # mini timeline
    card(s, 8.5, 2.3, 4.1, 3.55)
    tf = textbox(s, 8.75, 2.45, 3.6, 0.3)
    add_run(para(tf, first=True), t("数据划分", "Data split"), 10.5, NAVY, bold=True)
    x0, x1 = 8.75, 12.35
    rect(s, x0, 2.85, (x1 - x0) * 0.666, 0.5, fill=TEAL, radius=0.03)
    rect(s, x0 + (x1 - x0) * 0.6, 2.85, (x1 - x0) * 0.066, 0.5, fill=RGBColor(0x8F, 0xC3, 0xB8), radius=0.03)
    tf = textbox(s, x0 + 0.1, 2.95, 2.6, 0.3)
    add_run(para(tf, first=True), t("训练 17,544 h", "train 17,544 h"), 10, WHITE, bold=True)
    rect(s, x0 + (x1 - x0) * 0.666, 3.6, (x1 - x0) * 0.334, 0.5, fill=CORAL, radius=0.03)
    tf = textbox(s, x0 + (x1 - x0) * 0.666 + 0.1, 3.7, 1.5, 0.3)
    add_run(para(tf, first=True), t("测试 8,016 h", "test 8,016 h"), 10, WHITE, bold=True)
    tf = textbox(s, x0, 4.25, 3.6, 1.4)
    add_run(para(tf, first=True, line=1.35),
            t("2023–2024 训练（浅色为最后 10% 验证集，用于调参）；\n2025 全年独立测试。",
              "2023-2024 training (light = last 10% validation for tuning); 2025 held out."), 9.5, MUTED)
    big(s, 8.75, 5.0, "0", t("测试年参与调参的次数", "tuning touches on the test year"), 20, CORAL)

    bottom(s, t("说明", "Note"),
           t("四步按顺序执行；后四页是这四步跑出来的结果。",
             "The four stages run in order; the next slides report their results."), 2)
    notes(s, t("四步 + 评估协议，重点讲为什么按年切分。", "Four stages; why split by year."))


def s3_data():
    s = prs.slides.add_slide(BLANK)
    nav(s, 0)
    head(s, t("第一步 · 数据工程", "Step 1 · Data"),
         t("两个接口、按小时对齐、0 缺失，52 维特征", "Two APIs, hourly alignment, zero gaps, 52 features"), 25)
    bullets(s, 0.72, 2.2, 6.3, [
        (t("空气：", "Air: "), t("CAMS 再分析，六种污染物 PM2.5、PM10、SO₂、NO₂、CO、O₃。",
                                 "CAMS reanalysis, six pollutants.")),
        (t("气象：", "Weather: "), t("ERA5，气温、湿度、露点、气压、降水、风速、风向七项。",
                                    "ERA5: seven weather variables.")),
        (t("对齐：", "Align: "), t("两个 CSV 按小时 inner join：25,560 条、1,065 天，缺失为 0。",
                                  "inner join by hour: 25,560 rows, 1,065 days, zero missing.")),
        (t("特征：", "Features: "), t("52 维 = 24 小时 + 12 月 + 7 星期 + 1 年份 + 6 气象 + 风向 sin/cos。",
                                     "52 = 24 hours + 12 months + 7 weekdays + year + 6 weather + wind sin/cos.")),
        (t("设计理由：", "Why: "), t("时间抓周期、气象抓扩散；默认不放污染物，才能做“只用天气”的对照。",
                                    "calendar captures cycles, weather captures dispersion; no pollutants by default.")),
    ], size=11.5, gap=8)
    picture(s, "fig01_years.png", 7.3, 2.2, w=5.2)
    tf = textbox(s, 7.35, 5.15, 5.2, 0.3)
    add_run(para(tf, first=True), t("三年逐月均值：45 / 44 / 48 µg/m³", "Monthly means: 45 / 44 / 48"), 10, MUTED)

    bottom(s, t("来源", "Source"),
           t("CAMS 再分析（空气质量）+ ERA5（气象），Open-Meteo 接口，2023-01 至 2025-11。",
             "CAMS reanalysis + ERA5 via Open-Meteo, January 2023 to November 2025."), 3)
    notes(s, t("数据工程：两个接口、对齐、0 缺失、52 维；右图是三年逐月。",
               "Two APIs, aligned, 52 features; the chart shows three years of monthly means."))


def s4_algorithms():
    s = prs.slides.add_slide(BLANK)
    nav(s, 1)
    head(s, t("第二步 · 算法实现", "Step 2 · Algorithms"),
         t("7 个模型与 6 类指标，全部 NumPy 手写", "Seven models and six metrics, hand-written in NumPy"), 26)
    bullets(s, 0.72, 2.25, 7.1, [
        ("CART：", t("特征分 24 个分位箱，每个节点用一次 bincount + cumsum 评估全部切点；回归用平方误差，分类用 Gini。",
                     "quantile bins; one bincount + cumsum scores every cut; SSE for regression, Gini for classes.")),
        (t("随机森林 / 梯度提升：", "Forest / boosting: "),
         t("森林 150 棵 bootstrap 树；提升 300 棵、深度 6、学习率 0.06、行采样 0.8。",
           "150 bootstrap trees; boosting with 300 depth-6 trees, lr 0.06, row subsampling 0.8.")),
        (t("线性与聚类：", "Linear and clustering: "),
         t("岭回归闭式解；逻辑回归自写 Adam + L2；K-means++ 25 次重启；PCA 用 SVD。",
           "ridge in closed form; logistic with own Adam + L2; k-means++ 25 restarts; PCA by SVD.")),
        (t("指标：", "Metrics: "),
         t("RMSE、MAE、R²、AUC、F1、轮廓系数，全部手写；AUC 用秩统计量处理并列。",
           "RMSE, MAE, R2, AUC, F1, silhouette, all hand-written; AUC uses rank statistics.")),
        (t("工程：", "Engineering: "),
         t("约 700 行 NumPy，固定随机种子，实验输出一份 JSON，全部图表由它渲染。",
           "about 700 lines of NumPy, fixed seeds, one JSON drives every figure.")),
    ], size=12.5, gap=10)

    card(s, 8.55, 2.3, 4.05, 3.6)
    tf = textbox(s, 8.8, 2.45, 3.5, 0.3)
    add_run(para(tf, first=True), t("规模与代价", "Scale and cost"), 10.5, NAVY, bold=True)
    big(s, 8.8, 2.8, "7", t("个模型", "models"), 24)
    big(s, 8.8, 3.55, "700", t("行 NumPy", "lines of NumPy"), 22)
    big(s, 8.8, 4.3, "3", t("分钟跑完全部实验", "minutes for the full run"), 22, CORAL)
    tf = textbox(s, 8.8, 5.1, 3.5, 0.7)
    add_run(para(tf, first=True, line=1.3),
            t("环境里没有 scikit-learn。", "No scikit-learn in the environment."), 9.5, MUTED)

    bottom(s, t("说明", "Note"),
           t("所有模型共用同一份实现与同一套指标，保证后面六组结果可比。",
             "All models share one implementation and one metric suite, so the comparisons are fair."), 4)
    notes(s, t("算法实现：七个模型、指标、工程细节。", "Seven models, metrics, engineering."))


def s5_experiments():
    s = prs.slides.add_slide(BLANK)
    nav(s, 2)
    head(s, t("第三步 · 实验设计", "Step 3 · Experiments"),
         t("三组实验，同一份特征、同一个测试年", "Three experiments on the same features and test year"), 26)
    bullets(s, 0.72, 2.25, 7.2, [
        (t("回归 A：", "Regression A: "),
         t("只用天气与日历，三个模型；回答“气象能解释多少”。",
           "weather and calendar only; how much can meteorology explain.")),
        (t("回归 B：", "Regression B: "),
         t("同一模型加上 SO₂、NO₂、CO、O₃；与 A 构成“两组信息集”对照。",
           "same models plus four gases; a two-information-set control against A.")),
        (t("分类：", "Classification: "),
         t("逻辑回归、决策树、随机森林，目标 PM2.5 > 75（正类约 14%），阈值在验证集按 F1 选。",
           "logistic, tree, forest; target PM2.5 > 75 (positives about 14%), threshold tuned for F1.")),
        (t("聚类：", "Clustering: "),
         t("六种污染物日均值标准化后 K-means，k = 2…6 逐一比较轮廓系数。",
           "k-means on standardised daily pollutant means, k = 2...6 by silhouette.")),
        (t("控制变量：", "Controls: "),
         t("同一份 52 维特征、同一段训练年、同一个测试年；调参只在训练年末 10%。",
           "the same 52 features, the same training years, the same test year.")),
    ], size=12.5, gap=10)

    rows = [(t("回归 A", "Reg A"), t("岭 / 森林 / 提升", "ridge / forest / boosting"), "R², RMSE"),
            (t("回归 B", "Reg B"), t("同上 + 四种气体", "same + 4 gases"), "R², RMSE"),
            (t("分类", "Class."), t("逻辑 / 树 / 森林", "logistic / tree / forest"), "AUC, F1"),
            (t("聚类", "Clust."), t("K-means k=2…6", "k-means k=2...6"), t("轮廓系数", "silhouette"))]
    x0, y0 = 8.35, 2.3
    rect(s, x0, y0, 4.25, 0.42, fill=NAVY)
    for j, (label, xo, wd) in enumerate([(t("实验", "Exp"), 0.15, 1.3),
                                        (t("模型", "Models"), 1.5, 2.0),
                                        (t("指标", "Metrics"), 3.55, 0.6)]):
        tf = textbox(s, x0 + xo, y0 + 0.08, wd, 0.3)
        add_run(para(tf, first=True), label, 10, WHITE, bold=True)
    for i, row in enumerate(rows):
        y = y0 + 0.42 + i * 0.62
        rect(s, x0, y, 4.25, 0.62, fill=LIGHT if i % 2 == 0 else WHITE)
        for j, (val, xo) in enumerate(zip(row, (0.15, 1.5, 3.55))):
            tf = textbox(s, x0 + xo, y + 0.16, 2.0 if j == 1 else 1.2, 0.35)
            add_run(para(tf, first=True, line=1.1), val, 8.8 if j == 1 else 9.5, INK, bold=(j == 0))
    tf = textbox(s, x0, y0 + 0.42 + 4 * 0.62 + 0.1, 4.2, 0.3)
    add_run(para(tf, first=True), t("六组回归 + 三个分类器 + 聚类", "six regressions, three classifiers, clustering"),
            8.5, MUTED)

    bottom(s, t("说明", "Note"),
           t("A/B 的差就是“化学信息”的贡献；分类与聚类回答另外两个问题。",
             "B minus A is the contribution of chemistry; classification and clustering answer the other two questions."), 5)
    notes(s, t("三组实验与对照设计。", "Three experiments and the control design."))


def s6_results_reg():
    s = prs.slides.add_slide(BLANK)
    nav(s, 3)
    head(s, t("结果 1 · 回归与预警", "Result 1 · Regression and warning"),
         t("天气 0.45、加气体 0.74；预警 AUC 0.88", "Weather 0.45, gases 0.74; warning AUC 0.88"), 25)
    picture(s, "fig04_models.png", 0.55, 2.2, w=5.55)
    picture(s, "fig05_roc.png", 6.35, 2.2, w=3.95)
    card(s, 10.55, 2.2, 2.05, 3.3)
    tf = textbox(s, 10.75, 2.35, 1.7, 0.3)
    add_run(para(tf, first=True), t("关键数字", "Numbers"), 9.5, NAVY, bold=True)
    big(s, 10.75, 2.65, "0.45", t("仅天气", "weather"), 19, w=1.8)
    big(s, 10.75, 3.35, "0.74", t("加气体", "gases"), 19, w=1.8)
    big(s, 10.75, 4.05, "0.879", "AUC", 17, CORAL, w=1.8)
    tf = textbox(s, 10.75, 4.75, 1.75, 0.7)
    add_run(para(tf, first=True, line=1.25), t("F1 0.573（正类 14%）", "F1 0.573 (14% pos.)"), 8.5, MUTED)

    bullets(s, 0.72, 5.35, 12.0, [
        (t("仅天气：", "Weather only: "),
         t("提升树 0.45、森林 0.39、岭回归 0.32——树领先，说明关系不是简单可加。",
           "boosting 0.45, forest 0.39, ridge 0.32; trees lead, so it is not additive.")),
        (t("加气体：", "With gases: "),
         t("提升树 0.74（RMSE 18.3）、岭回归 0.67、森林 0.65；预警逻辑回归 AUC 0.879，1,200 个超标小时中命中 767、漏报 433。",
           "boosting 0.74 (RMSE 18.3), ridge 0.67, forest 0.65; logistic AUC 0.879, 767 hits of 1,200.")),
    ], size=10.5, gap=6)

    bottom(s, t("读图", "Reading"),
           t("左：六组回归的测试年 R²；右：仅用天气的逻辑回归 ROC。阈值在验证集选，测试年不变。",
             "Left: six regressions on the test year. Right: weather-only ROC."), 6)
    notes(s, t("回归 0.45→0.74；分类 AUC 0.879、F1 0.573。", "0.45 to 0.74; AUC 0.879."))


def s7_results_other():
    s = prs.slides.add_slide(BLANK)
    nav(s, 3)
    head(s, t("结果 2 · 分型与归因", "Result 2 · Regimes and drivers"),
         t("四种空气、四种应对；月份与风速主导预警", "Four regimes, four responses; month and wind dominate"), 25)
    picture(s, "fig06_clusters.png", 0.5, 2.2, w=5.15)

    # importance bars
    items = [("月份", "Month", 0.182), ("风速", "Wind speed", 0.103), ("小时", "Hour", 0.055),
             ("气压", "Pressure", 0.023), ("风向", "Wind dir.", 0.011)]
    x_lab, x_bar, top, maxw = 6.35, 7.55, 2.45, 3.6
    tf = textbox(s, 6.35, 2.2, 6.0, 0.3)
    add_run(para(tf, first=True), t("置换重要性（打乱特征块后的 ΔAUC）",
                                    "Permutation importance (ΔAUC when shuffled)"), 10.5, NAVY, bold=True)
    vmax = items[0][2]
    for i, (cn, en, v) in enumerate(items):
        y = top + i * 0.5
        tf = textbox(s, x_lab, y, 1.1, 0.3)
        add_run(para(tf, first=True, align=PP_ALIGN.RIGHT), cn if CN else en, 10, INK)
        w = maxw * v / vmax
        rect(s, x_bar, y + 0.05, max(w, 0.06), 0.22,
             fill=TEAL if i == 0 else (RGBColor(0x7F, 0xB2, 0xA6) if i < 3 else RGBColor(0xC9, 0xD9, 0xD4)))
        tf = textbox(s, x_bar + w + 0.1, y, 0.8, 0.3)
        add_run(para(tf, first=True), f"{v:.3f}", 9, MUTED)

    bullets(s, 0.72, 5.5, 12.0, [
        (t("四类：", "Regimes: "),
         t("清洁 391 天（29）、冬季霾 373 天（58）、夏季臭氧 222 天（O₃ 89）、重度霾 79 天（107）；k=4，轮廓系数 0.277。",
           "clean 391 (29), winter smog 373 (58), summer ozone 222 (O3 89), severe haze 79 (107); k = 4.")),
        (t("含义：", "Meaning: "),
         t("季节决定“有没有风险”，风决定“风险能不能散掉”；冬季减排、夏季管交通、重度霾启动应急。",
           "season sets the risk, wind decides dispersion; different responses per regime.")),
    ], size=10.5, gap=6)

    bottom(s, t("读图", "Reading"),
           t("左：每天一个点，颜色为聚类类型；右：打乱一个特征块后 AUC 的平均下降（5 次）。",
             "Left: one dot per day, coloured by regime. Right: mean AUC drop over five shuffles."), 7)
    notes(s, t("聚类四类 + 置换重要性：月份 0.182、风速 0.103。", "Four regimes; month 0.182, wind 0.103."))


def s8_conclusion():
    s = prs.slides.add_slide(BLANK)
    nav(s, None)
    head(s, t("结论", "Conclusions"), t("平均值稳定，尾部在变差", "A stable average, a worsening tail"), 25)
    bullets(s, 0.72, 2.15, 7.0, [
        (t("趋势：", "Trend: "),
         t("1–11 月均值 45 / 44 / 48 基本不动，但超标小时占比从 9.7% 升到 15.0%。",
           "January-November means 45 / 44 / 48; exceedance rose from 9.7% to 15.0%.")),
        (t("驱动：", "Drivers: "),
         t("风速是第一开关（静风 70、大风 24）；风向只有 42–55。",
           "wind speed is the switch (calm 70, windy 24); direction only 42-55.")),
        (t("预测：", "Prediction: "),
         t("天气 0.45，加气体 0.74；预警仅用天气即可达 AUC 0.879。",
           "weather 0.45, gases 0.74; warning AUC 0.879 from weather alone.")),
        (t("分型：", "Segmentation: "),
         t("1,065 天分为清洁、冬季霾、夏季臭氧、重度霾四类。",
           "1,065 days split into four regimes.")),
        (t("局限：", "Limits: "),
         t("再分析而非单站、单点、无滞后污染；下一步加滞后 PM2.5 与分位数损失。",
           "reanalysis not a station, one point, no lags; next: lagged PM2.5 and quantile loss.")),
    ], size=11, gap=8)
    picture(s, "fig07_daily.png", 7.95, 2.2, w=4.55)
    tf = textbox(s, 7.98, 3.95, 4.6, 0.3)
    add_run(para(tf, first=True), t("日均 PM2.5 与 30 日均值（2023–2025）",
                                    "Daily PM2.5 and its 30-day mean"), 9.5, MUTED)

    rect(s, 0.72, 6.15, 12.0, 0.42, fill=TINT, radius=0.04)
    tf = textbox(s, 0.95, 6.23, 11.6, 0.3)
    add_run(para(tf, first=True),
            t("谢谢各位老师，欢迎提问。代码与数据：github.com/319541783/nanjing-pm25-github",
              "Thank you. Code and data: github.com/319541783/nanjing-pm25-github"), 10.5, INK)

    bottom(s, t("说明", "Note"),
           t("8 页 = 四步流程 + 两类结果；每页的要点都可以展开成 30 秒的说明。",
             "Eight slides: four stages plus two result pages."), 8)
    notes(s, t("结论 + 致谢。", "Conclusions and thanks."))


if __name__ == "__main__":
    s1_cover()
    s2_workflow()
    s3_data()
    s4_algorithms()
    s5_experiments()
    s6_results_reg()
    s7_results_other()
    s8_conclusion()
    out = OUT / ("Nanjing_PM25_Slides_CN_8p.pptx" if CN else "Nanjing_PM25_Slides_EN_8p.pptx")
    prs.save(out)
    print("saved", out)
