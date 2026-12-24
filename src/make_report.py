"""Build the Nanjing report (English or Chinese): python make_report.py en|cn"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
FIG = ROOT / "figures"
OUT = ROOT / "outputs"
R = json.loads((OUT / "results.json").read_text(encoding="utf-8"))
EDA = R["eda"]
PROF = {p["label"]: p for p in R["clustering"]["profiles"]}

INK = RGBColor(0x1A, 0x1A, 0x1A)
GREY = RGBColor(0x55, 0x55, 0x55)
MODEL_CN = {"Mean baseline": "均值基线", "Ridge regression": "岭回归",
            "Random forest": "随机森林", "Gradient boosting": "梯度提升",
            "Logistic regression": "逻辑回归", "Decision tree": "决策树"}
LABEL_CN = {"Clean days": "清洁日", "Summer ozone": "夏季臭氧",
            "Winter smog": "冬季霾", "Severe haze": "重度霾"}


def build(lang: str):
    cn = lang == "cn"
    body = "SimSun" if cn else "Times New Roman"
    head = "Microsoft YaHei" if cn else "Times New Roman"
    line = 1.36 if cn else 1.24

    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Inches(8.27), Inches(11.69)
    for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
        setattr(sec, side, Inches(0.85))

    st = doc.styles["Normal"]
    st.font.name = body
    st.font.size = Pt(10)
    st.font.color.rgb = INK
    st.element.rPr.rFonts.set(qn("w:eastAsia"), body)
    st.paragraph_format.space_before = Pt(0)
    st.paragraph_format.space_after = Pt(0)
    st.paragraph_format.line_spacing = line

    def font(run, name, size, bold=False, color=INK):
        run.font.name = name
        run.font.size = Pt(size)
        run.font.bold = bold
        run.font.color.rgb = color
        rPr = run._element.get_or_add_rPr()
        rf = rPr.find(qn("w:rFonts"))
        if rf is None:
            rf = OxmlElement("w:rFonts")
            rPr.append(rf)
        rf.set(qn("w:eastAsia"), name)

    def para(text, size=10, align="just", indent=0.32 if cn else 0.18,
             before=0, after=0, bold=False, color=INK):
        p = doc.add_paragraph()
        pf = p.paragraph_format
        pf.space_before = Pt(before)
        pf.space_after = Pt(after)
        pf.line_spacing = line
        pf.first_line_indent = Inches(indent)
        pf.alignment = {"just": WD_ALIGN_PARAGRAPH.JUSTIFY,
                        "center": WD_ALIGN_PARAGRAPH.CENTER,
                        "left": WD_ALIGN_PARAGRAPH.LEFT}[align]
        font(p.add_run(text), body, size, bold, color)
        return p

    def h1(text):
        p = doc.add_paragraph()
        pf = p.paragraph_format
        pf.space_before = Pt(13)
        pf.space_after = Pt(4)
        pf.keep_with_next = True
        font(p.add_run(text), head, 12.5, True)

    def h2(text):
        p = doc.add_paragraph()
        pf = p.paragraph_format
        pf.space_before = Pt(9)
        pf.space_after = Pt(2)
        pf.keep_with_next = True
        font(p.add_run(text), head, 10.5, True)

    def caption(text, size=9):
        p = doc.add_paragraph()
        pf = p.paragraph_format
        pf.space_before = Pt(3)
        pf.space_after = Pt(9)
        pf.first_line_indent = Inches(0)
        pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        font(p.add_run(text), body, size)

    def figure(path, cap, width=6.1):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(8)
        p.paragraph_format.space_after = Pt(2)
        p.add_run().add_picture(str(path), width=Inches(width))
        caption(cap)

    def shade(cell, hex_color):
        tcPr = cell._tc.get_or_add_tcPr()
        shd = OxmlElement("w:shd")
        shd.set(qn("w:val"), "clear")
        shd.set(qn("w:color"), "auto")
        shd.set(qn("w:fill"), hex_color)
        tcPr.append(shd)

    def table(headers, rows, widths, cap, size=8.6):
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(8)
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.keep_with_next = True
        font(p.add_run(cap), body, 9)
        t = doc.add_table(rows=1, cols=len(headers))
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        t.autofit = False
        t.style = "Table Grid"
        for i, htxt in enumerate(headers):
            cell = t.rows[0].cells[i]
            cell.text = ""
            pp = cell.paragraphs[0]
            pp.paragraph_format.space_before = Pt(2)
            pp.paragraph_format.space_after = Pt(2)
            pp.alignment = WD_ALIGN_PARAGRAPH.LEFT if i == 0 else WD_ALIGN_PARAGRAPH.RIGHT
            font(pp.add_run(htxt), body, size, True)
            shade(cell, "EDF1F5")
        for row in rows:
            cells = t.add_row().cells
            for i, val in enumerate(row):
                cells[i].text = ""
                pp = cells[i].paragraphs[0]
                pp.paragraph_format.space_before = Pt(2)
                pp.paragraph_format.space_after = Pt(2)
                pp.alignment = (WD_ALIGN_PARAGRAPH.LEFT if i == 0
                                else WD_ALIGN_PARAGRAPH.RIGHT)
                font(pp.add_run(val), body, size)
        for row in t.rows:
            for i, wd in enumerate(widths):
                row.cells[i].width = Inches(wd)
        borders = OxmlElement("w:tblBorders")
        for edge, sz in (("top", 8), ("bottom", 8), ("insideH", 4),
                         ("left", 0), ("right", 0), ("insideV", 0)):
            el = OxmlElement(f"w:{edge}")
            el.set(qn("w:val"), "single" if sz else "none")
            el.set(qn("w:sz"), str(sz))
            el.set(qn("w:color"), "666666")
            borders.append(el)
        t._tbl.tblPr.append(borders)

    # ---------------- title ------------------------------------------------
    t = doc.add_paragraph()
    t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    t.paragraph_format.space_after = Pt(6)
    font(t.add_run(
        "南京 PM2.5 的模式、归因与预警——基于 2023–2025 年 25,560 条逐小时数据的研究" if cn else
        "Patterns, Drivers and Early Warning of Nanjing PM2.5: "
        "A Study of 25,560 Hourly Records (2023-2025)"),
        head, 15, True)

    s2 = doc.add_paragraph()
    s2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    s2.paragraph_format.space_after = Pt(14)
    font(s2.add_run("姓名　学号　·　电子信息　·　机器学习课程项目" if cn else
                    "Name Surname  \u00b7  Student ID  \u00b7  Electronic Information  \u00b7  "
                    "Machine Learning Course Project"), body, 9.5, False, GREY)

    abstract = (
        "本文使用南京 2023 年 1 月至 2025 年 11 月的 25,560 条逐小时空气与气象记录，"
        "回答四个问题：三年间空气是否改善、气象能解释多少、污染小时能否提前标记、空气日可分为几类。"
        "在严格时间外推的留出集（2025 年）上，仅用日历与气象的提升树解释 45% 的小时方差；"
        "加入 SO₂、NO₂、CO、O₃ 后达到 0.74（RMSE 18.3 µg/m³）。风速是最强开关：静风小时平均 "
        f"{EDA['wind_bin']['(0, 5]']:.0f} µg/m³，大风小时仅 {EDA['wind_bin']['(20, 60]']:.0f}；"
        "风向差异只有 42 到 55，明显弱于北方城市。只用气象的逻辑回归对超过 75 µg/m³ 的小时给出 "
        "AUC 0.88 的排序，但 F1 只有 0.57——因为南京超标小时仅占 14%。对 1,065 天聚类得到清洁日、"
        "夏季臭氧、冬季霾与重度霾四类。三年 1–11 月均值为 45、44、48，但超标小时占比从 9.7% 升到 "
        "15.0%：平均值稳定，尾部在变差。"
        if cn else
        "We mine 25,560 hourly air-quality and weather records from Nanjing (January 2023 to "
        "November 2025) to answer four questions: has the air improved, how much can weather "
        "explain, can dirty hours be flagged in advance, and how many kinds of air day are there? "
        "On a strictly forward holdout (2025), a gradient-boosting model using calendar and weather "
        "explains 45% of hourly variance; adding SO2, NO2, CO and O3 lifts it to 0.74 "
        "(RMSE 18.3 ug/m3). Wind speed is the switch: calm hours average "
        f"{EDA['wind_bin']['(0, 5]']:.0f} ug/m3 against {EDA['wind_bin']['(20, 60]']:.0f} for the "
        "windiest, while direction ranges only from 42 to 55 -- much weaker than in northern "
        "cities. A weather-only logistic model ranks hours above 75 ug/m3 with AUC 0.88, but F1 is "
        "only 0.57 because exceedances are 14% of the test year. Clustering the 1,065 days yields "
        "clean, summer-ozone, winter-smog and severe-haze regimes. January-November means are 45, "
        "44 and 48, yet the exceedance share rises from 9.7% to 15.0%: a stable average with a "
        "worsening tail.")
    p = doc.add_paragraph()
    p.paragraph_format.first_line_indent = Inches(0.32 if cn else 0.18)
    p.paragraph_format.space_after = Pt(8)
    p.paragraph_format.line_spacing = line
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    font(p.add_run("摘要　" if cn else "Abstract. "), head, 10, True)
    font(p.add_run(abstract), body, 10)

    kw = doc.add_paragraph()
    kw.paragraph_format.first_line_indent = Inches(0.32 if cn else 0.18)
    kw.paragraph_format.space_after = Pt(10)
    kw.paragraph_format.line_spacing = line
    font(kw.add_run("关键词　" if cn else "Keywords. "), head, 10, True)
    font(kw.add_run("PM2.5；空气质量；风速；梯度提升；预警；聚类" if cn else
                    "PM2.5; air quality; wind speed; gradient boosting; early warning; "
                    "clustering"), body, 10)

    avail = doc.add_paragraph()
    avail.paragraph_format.first_line_indent = Inches(0.32 if cn else 0.18)
    avail.paragraph_format.space_after = Pt(10)
    avail.paragraph_format.line_spacing = line
    font(avail.add_run("代码与数据　" if cn else "Code and data. "), head, 10, True)
    font(avail.add_run("https://github.com/319541783/nanjing-pm25-github"), body, 10)

    # ---------------- 1 ----------------------------------------------------
    h1("1　引言" if cn else "1  Introduction")
    para(
        "南京位于长江下游，是一座典型的平原城市：冬季受北方冷空气与本地排放共同影响，"
        "夏季则受光化学与区域输送支配。与北方城市相比，它的年均浓度更低，污染更多以"
        "“过程”而非“常态”的形式出现——这恰好让“平均值”与“尾部”的差别变得重要。"
        if cn else
        "Nanjing sits on the lower Yangtze, a flat city where winter pollution is shaped by cold "
        "air from the north together with local emissions, and summer pollution by photochemistry "
        "and regional transport. Compared with northern cities its annual mean is lower and "
        "pollution arrives as episodes rather than as a chronic state -- which makes the distinction "
        "between the average and the tail important.")
    para(
        "研究围绕四个问题：(RQ1) 三年间空气是否改善？(RQ2) 仅用日历与气象能解释多少小时 PM2.5？"
        "(RQ3) 能否只用气象提前标记超过国标的小时？(RQ4) 空气日是否聚成若干化学类型？"
        "数据为 2023-01 至 2025-11 的 25,560 条逐小时记录，来自 Open-Meteo 的 CAMS 再分析与 "
        "ERA5 气象，按小时对齐，无缺失。"
        if cn else
        "Four questions guide the work: (RQ1) has the air improved? (RQ2) how much of hourly PM2.5 "
        "can calendar and weather explain? (RQ3) can hours above the national limit be flagged from "
        "weather alone? (RQ4) do days cluster into distinct chemical types? The data are 25,560 "
        "hourly records from January 2023 to November 2025, from Open-Meteo (CAMS reanalysis for air "
        "quality, ERA5 for weather), aligned by hour with no gaps.")
    para(
        "贡献有三点：一套全部由 NumPy 从零实现、可复现的流程；一个严格前推的评估"
        "（2023–2024 训练、2025 测试）；以及一个把“平均”与“尾部”分开报告的结果。"
        if cn else
        "The contributions are threefold: a reproducible pipeline implemented from scratch in "
        "NumPy; a strictly forward evaluation (train 2023-2024, test 2025); and a result that "
        "separates the average from the tail.")

    para(
        "与已有工作相比，本文的定位有三点不同。Zhang 等（2017）用北方多站点数据质疑了“快速改善”"
        "的叙事，本文在长江下游城市上检验同一问题，得到“平均值稳定、尾部变差”的结论；"
        "Zheng 等（2013）关注空间细粒度推断，本文则在单点时间序列上把预测、预警与分型拆开；"
        "CAMS 再分析（Inness 等，2015）提供了物理一致的多污染物场，使“加气体能提升多少”"
        "可以被干净地度量。"
        if cn else
        "Three things distinguish this study from earlier work. Zhang et al. (2017) used "
        "multi-site data from the north to question the narrative of rapid improvement; we test "
        "the same question in a lower-Yangtze city and find a stable average with a worsening "
        "tail. Zheng et al. (2013) focused on fine-grained spatial inference, whereas we separate "
        "prediction, warning and segmentation on a single time series. The CAMS reanalysis "
        "(Inness et al., 2015) supplies a physically consistent multi-pollutant field, which lets "
        "the question 'how much do the gases add' be measured cleanly.")

    # ---------------- 2 ----------------------------------------------------
    h1("2　数据" if cn else "2  Data")
    para(
        "数据覆盖 2023 年 1 月 1 日至 2025 年 11 月 30 日，共 25,560 小时、1,065 天。六个污染物为 "
        f"PM2.5、PM10、SO₂、NO₂、CO、O₃；七个气象变量为 2 米气温、相对湿度、露点、气压、降水、"
        f"10 米风速与风向。PM2.5 均值 {EDA['mean_pm25']:.1f} µg/m³、中位数 "
        f"{EDA['median_pm25']:.1f}、最大值 {EDA['max_pm25']:.0f}；"
        f"{EDA['share_above_75']*100:.1f}% 的小时超过 75 µg/m³，"
        f"{EDA['share_above_150']*100:.1f}% 超过 150。"
        if cn else
        "The panel covers 1 January 2023 to 30 November 2025: 25,560 hours and 1,065 days. The six "
        "pollutants are PM2.5, PM10, SO2, NO2, CO and O3; the seven weather variables are 2 m "
        "temperature, relative humidity, dew point, pressure, precipitation, 10 m wind speed and "
        f"wind direction. PM2.5 has mean {EDA['mean_pm25']:.1f} ug/m3, median "
        f"{EDA['median_pm25']:.1f} and maximum {EDA['max_pm25']:.0f}; "
        f"{EDA['share_above_75']*100:.1f}% of hours exceed 75 ug/m3 and "
        f"{EDA['share_above_150']*100:.1f}% exceed 150.")
    para(
        "评估按年切分：2023–2024 年共 17,544 小时训练，2025 年 8,016 小时测试；测试年不参与拟合、"
        "超参数选择或阈值调整。数据为再分析产品，因此结论按“城市尺度逐小时序列”理解，"
        "而不是某一监测站的读数。"
        if cn else
        "Evaluation is split by year: 17,544 hours from 2023-2024 train the models and 8,016 hours "
        "from 2025 test them; the test year is never used for fitting, tuning or threshold "
        "selection. The data are a reanalysis product, so the conclusions describe a city-scale "
        "hourly series rather than the reading of a particular monitor.")

    para(
        "需要说明数据口径。CAMS 再分析把卫星与地面观测同化进化学传输模式，输出空间连续的"
        "逐小时浓度；ERA5 提供同分辨率的气象。两者都不是单站实测，因此结论应理解为“城市尺度"
        "平均状态”。这对趋势、节律与预警是合适的；对布点或执法则不够。"
        if cn else
        "A note on provenance. The CAMS reanalysis assimilates satellite and surface observations "
        "into a chemical transport model and outputs spatially continuous hourly concentrations; "
        "ERA5 supplies meteorology on the same grid. Neither is a single-station measurement, so "
        "the conclusions describe city-scale average states. That is appropriate for trend, rhythm "
        "and warning questions; it is not enough for siting or enforcement.")

    # ---------------- 3 ----------------------------------------------------
    h1("3　方法" if cn else "3  Method")
    para(
        "设计矩阵共 52 列：24 个小时哑变量、12 个月份哑变量、7 个星期哑变量、连续年份项，"
        "气温、湿度、露点、气压、降水、风速，以及风向角的正弦与余弦。默认不含任何污染物；"
        "第二组设计再加入 SO₂、NO₂、CO、O₃。"
        if cn else
        "The design matrix has 52 columns: 24 hour dummies, 12 month dummies, 7 weekday dummies, a "
        "continuous year term, temperature, humidity, dew point, pressure, rain, wind speed, and the "
        "sine and cosine of wind direction. No pollutant is included by default; a second design "
        "adds SO2, NO2, CO and O3.")
    para(
        "模型包括岭回归、随机森林（150 棵）与梯度提升（300 棵、深度 6）；分类使用逻辑回归、"
        "单棵决策树与随机森林，阈值在验证集上按 F1 调优；聚类对六种污染物日均值标准化后用 "
        "K-means，簇数由轮廓系数与可解释性共同决定。全部模型以 NumPy 实现，随机种子固定。"
        if cn else
        "Models are ridge regression, random forest (150 trees) and gradient boosting (300 depth-6 "
        "trees). Classification uses logistic regression, a single tree and a random forest, with "
        "the threshold tuned for F1 on validation. Clustering standardises the daily means of the "
        "six pollutants and applies k-means, with k chosen from the silhouette curve and "
        "interpretability. All models are implemented in NumPy with fixed seeds.")

    para(
        "实现上，数据加载、特征构造、模型、指标、实验与绘图分属不同模块；随机种子固定，"
        "实验脚本输出一份包含全部报告数字的 JSON，图由该文件渲染，整份报告可在几分钟内重建。"
        if cn else
        "In implementation, loading, feature construction, models, metrics, experiments and "
        "plotting live in separate modules; seeds are fixed, the experiment script writes a single "
        "JSON with every reported number, and the figures are rendered from it. The report rebuilds "
        "in a few minutes, so every number is traceable.")

    # ---------------- 4 ----------------------------------------------------
    h1("4　结果" if cn else "4  Results")
    h2("4.1　三年趋势" if cn else "4.1  Three years")
    ann, sh = EDA["annual_jan_nov"], EDA["share75_jan_nov"]
    para(
        f"图 1 给出逐月均值。按 1–11 月同期比较，2023 年为 {ann['2023']:.0f} µg/m³、2024 年 "
        f"{ann['2024']:.0f}、2025 年 {ann['2025']:.0f}；三年几乎持平。但超过 75 的小时占比从 "
        f"{sh['2023']*100:.1f}% 升到 {sh['2024']*100:.1f}% 与 {sh['2025']*100:.1f}%："
        "平均值稳定，尾部在变差。最脏的日子集中在 2025 年 1 月（日均 199、176、155 µg/m³）。"
        if cn else
        f"Figure 1 shows monthly means. Comparing January to November, 2023 averaged "
        f"{ann['2023']:.0f} ug/m3, 2024 {ann['2024']:.0f} and 2025 {ann['2025']:.0f}: essentially "
        f"flat. Yet the share of hours above 75 rose from {sh['2023']*100:.1f}% to "
        f"{sh['2024']*100:.1f}% and {sh['2025']*100:.1f}% -- a stable average with a worsening "
        "tail. The dirtiest days cluster in January 2025 (daily means of 199, 176 and 155 ug/m3).")
    figure(FIG / "fig01_years.png",
           "图 1　逐月平均 PM2.5（图例括号内为 1–11 月均值）。" if cn else
           "Figure 1. Mean PM2.5 by month, 2023-2025. January-November means are given in brackets.",
           width=6.2)

    h2("4.2　冬季与夜间" if cn else "4.2  Winter evenings")
    para(
        "图 2 把小时与月份摊开。12 月平均 76 µg/m³、1 月 75，7 月只有 29；日内峰值在 21:00 前后"
        "（均值 61），下午 15:00 最低（34）。与北方城市不同，南京的峰值出现在傍晚而不是深夜，"
        "说明交通排放与边界层塌缩在这里共同起作用。"
        if cn else
        "Figure 2 unfolds the data by hour and month. December averages 76 ug/m3 and January 75, "
        "against 29 in July; the daily peak sits around 21:00 (mean 61) and the minimum at 15:00 "
        "(34). Unlike northern cities the peak is in the evening rather than late at night, which "
        "points to traffic emissions combining with the collapsing boundary layer.")
    figure(FIG / "fig02_heatmap.png",
           "图 2　小时×月份的平均 PM2.5。" if cn else
           "Figure 2. Mean PM2.5 by hour of day and month.", width=6.4)

    h2("4.3　风是开关" if cn else "4.3  Wind is the switch")
    wb = EDA["wind_bin"]
    ws = EDA["wind_sector"]
    para(
        f"风速是最强的气象变量：小于 5 km/h 的小时平均 {wb['(0, 5]']:.0f} µg/m³，"
        f"5–10 为 {wb['(5, 10]']:.0f}，10–15 为 {wb['(10, 15]']:.0f}，15–20 为 "
        f"{wb['(15, 20]']:.0f}，大于 20 只有 {wb['(20, 60]']:.0f}——相差约 3 倍。"
        f"风向的影响小得多：东北风 {ws['NE']:.0f}、西风 {ws['W']:.0f}，"
        "整个方向的极差不到 15 µg/m³。"
        if cn else
        f"Wind speed is the strongest weather variable: hours below 5 km/h average "
        f"{wb['(0, 5]']:.0f} ug/m3, then {wb['(5, 10]']:.0f}, {wb['(10, 15]']:.0f}, "
        f"{wb['(15, 20]']:.0f} and {wb['(20, 60]']:.0f} -- a factor of about three. Direction "
        f"matters far less: north-east {ws['NE']:.0f}, west {ws['W']:.0f}, a range of under "
        "15 ug/m3 across all sectors.")
    figure(FIG / "fig03_wind.png",
           "图 3　左：按风速分组的平均 PM2.5；右：按来风方向。" if cn else
           "Figure 3. Left: mean PM2.5 by wind-speed bin. Right: by wind direction.", width=6.5)

    h2("4.4　天气与化学各解释多少" if cn else "4.4  What weather explains")
    w = {r["model"]: r for r in R["regression_weather"]}
    g = {r["model"]: r for r in R["regression_gases"]}
    para(
        f"表 2 比较两组信息集。只用天气时，梯度提升达到 R² = {w['Gradient boosting']['r2']:.3f}"
        f"（RMSE {w['Gradient boosting']['rmse']:.1f}），随机森林 "
        f"{w['Random forest']['r2']:.3f}，岭回归 {w['Ridge regression']['r2']:.3f}——树已经领先，"
        "说明南京的天气与 PM2.5 不是简单可加。加入四种同址气体后，梯度提升升到 "
        f"{g['Gradient boosting']['r2']:.3f}（RMSE {g['Gradient boosting']['rmse']:.1f}），"
        f"岭回归 {g['Ridge regression']['r2']:.3f}。"
        if cn else
        f"Table 2 compares the two information sets. With weather alone, boosting reaches "
        f"R2 = {w['Gradient boosting']['r2']:.3f} (RMSE {w['Gradient boosting']['rmse']:.1f}), the "
        f"forest {w['Random forest']['r2']:.3f} and ridge {w['Ridge regression']['r2']:.3f}; the "
        "trees already lead, so the weather-PM2.5 relation here is not simply additive. Adding the "
        f"four gases lifts boosting to {g['Gradient boosting']['r2']:.3f} "
        f"(RMSE {g['Gradient boosting']['rmse']:.1f}) and ridge to "
        f"{g['Ridge regression']['r2']:.3f}.")
    table(["模型" if cn else "Model", "天气 R²", "天气 RMSE", "加气体 R²", "加气体 RMSE"],
          [[(MODEL_CN if cn else {}).get(r["model"], r["model"]), f"{r['r2']:.3f}",
            f"{r['rmse']:.1f}", f"{g2['r2']:.3f}", f"{g2['rmse']:.1f}"]
           for r, g2 in zip(R["regression_weather"], R["regression_gases"])],
          [1.7, 1.0, 1.05, 1.0, 1.05],
          "表 2　留出年（2025）上的表现：仅天气 vs. 加入四种气体。" if cn else
          "Table 2. Holdout performance on 2025: weather only versus adding the four gases.")

    figure(FIG / "fig04_models.png",
           "图 4　留出集 R²：仅用天气（浅色）与加入四种同址气体（深色）。" if cn else
           "Figure 4. Holdout R2 with weather only (light) and with the four gases (dark).",
           width=5.8)
    gi = R["group_importance"]
    imp_labels = {"hour": ("小时", "Hour"), "month": ("月份", "Month"),
                  "weekday": ("星期", "Weekday"), "year": ("年份", "Year"),
                  "temp": ("气温", "Temperature"), "humidity": ("湿度", "Humidity"),
                  "dew": ("露点", "Dew point"), "pressure": ("气压", "Pressure"),
                  "rain": ("降水", "Rain"), "wind_speed": ("风速", "Wind speed"),
                  "wind_dir": ("风向", "Wind direction")}
    table(["特征块" if cn else "Feature block", "相对重要性" if cn else "Importance"],
          [[imp_labels[k][0] if cn else imp_labels[k][1], f"{v*100:.1f}%"]
           for k, v in sorted(gi.items(), key=lambda kv: -kv[1]) if k in imp_labels],
          [2.4, 1.6],
          "表 3　只用天气的随机森林中各特征块的重要性。" if cn else
          "Table 3. Relative importance of feature blocks in the weather-only forest.")
    para(
        "表 3 与 4.3 节一致：风速单独贡献约 28%，月份 12%，风向 12%，其余气象与日历变量各占 5–7%。"
        "值得注意的是“小时”只占 4.8%——南京的日内变化更多由边界层与风驱动，而不是固定钟点。"
        if cn else
        "Table 3 agrees with Section 4.3: wind speed contributes about 28%, month 12%, wind "
        "direction 12%, and the remaining weather and calendar variables 5-7% each. Note that "
        "'hour of day' contributes only 4.8%: the diurnal cycle here is driven more by the boundary "
        "layer and wind than by fixed clock time.")

    h2("4.5　能否提前标出污染小时" if cn else "4.5  Flagging dirty hours")
    lr = next(c for c in R["classification"] if c["model"] == "Logistic regression")
    rf = next(c for c in R["classification"] if c["model"] == "Random forest")
    para(
        f"分类只使用气象。表 3 显示：逻辑回归 AUC {lr['auc']:.3f}、准确率 {lr['accuracy']:.3f}，"
        f"但 F1 只有 {lr['f1']:.3f}；随机森林 AUC {rf['auc']:.3f}、准确率 {rf['accuracy']:.3f}。"
        "F1 偏低不是模型失败，而是正类稀少（约 14%）的必然结果——这也是本文同时报告 AUC 与 F1 "
        "的原因：前者衡量排序，后者衡量某个工作点。"
        if cn else
        f"Classification uses weather only. Table 3 shows logistic regression at AUC "
        f"{lr['auc']:.3f} and accuracy {lr['accuracy']:.3f}, but F1 only {lr['f1']:.3f}; the random "
        f"forest reaches AUC {rf['auc']:.3f} and accuracy {rf['accuracy']:.3f}. The low F1 is not a "
        "failure but the arithmetic of a 14% positive class, and it is why both AUC (ranking) and "
        "F1 (one operating point) are reported.")
    table(["模型" if cn else "Model", "准确率" if cn else "Acc.",
           "F1", "AUC"],
          [[(MODEL_CN if cn else {}).get(c["model"], c["model"]),
            f"{c['accuracy']:.3f}", f"{c['f1']:.3f}", f"{c['auc']:.3f}"]
           for c in R["classification"]],
          [2.2, 1.0, 0.9, 0.9],
          "表 3　仅用天气对 PM2.5 > 75 µg/m³ 小时的分类（2025 年）。" if cn else
          "Table 3. Classification of hours above 75 ug/m3 from weather alone (2025).")

    h2("4.6　四种空气" if cn else "4.6  Four kinds of air")
    para(
        f"对 1,065 天聚类，轮廓系数在 k=2 时最高（0.405），之后趋于平缓（k=3 为 0.294，"
        f"k=4 为 0.277）。取 k=4，因为它在水平之外还分出了化学类型：清洁日 "
        f"{PROF['Clean days']['n_days']} 天（PM2.5 {PROF['Clean days']['pm25']:.0f}）；"
        f"夏季臭氧 {PROF['Summer ozone']['n_days']} 天（O₃ {PROF['Summer ozone']['o3']:.0f}，"
        f"PM2.5 {PROF['Summer ozone']['pm25']:.0f}）；冬季霾 {PROF['Winter smog']['n_days']} 天"
        f"（PM2.5 {PROF['Winter smog']['pm25']:.0f}）；重度霾 {PROF['Severe haze']['n_days']} 天"
        f"（PM2.5 {PROF['Severe haze']['pm25']:.0f}，CO {PROF['Severe haze']['co']:.0f}）。"
        if cn else
        f"Clustering the 1,065 days gives a silhouette peak at k = 2 (0.405) and a plateau "
        f"afterwards (0.294 at k = 3, 0.277 at k = 4). We take k = 4 because it separates "
        f"chemistry as well as level: clean days ({PROF['Clean days']['n_days']}, PM2.5 "
        f"{PROF['Clean days']['pm25']:.0f}), summer ozone "
        f"({PROF['Summer ozone']['n_days']}, O3 {PROF['Summer ozone']['o3']:.0f} with PM2.5 "
        f"{PROF['Summer ozone']['pm25']:.0f}), winter smog ({PROF['Winter smog']['n_days']}, PM2.5 "
        f"{PROF['Winter smog']['pm25']:.0f}) and severe haze ({PROF['Severe haze']['n_days']}, "
        f"PM2.5 {PROF['Severe haze']['pm25']:.0f} and CO {PROF['Severe haze']['co']:.0f}).")
    table(["类型" if cn else "Regime", "天数" if cn else "Days", "PM2.5", "PM10", "SO₂",
           "NO₂", "CO", "O₃"],
          [[(LABEL_CN if cn else {}).get(p["label"], p["label"]), str(p["n_days"]),
            f"{p['pm25']:.0f}", f"{p['pm10']:.0f}", f"{p['so2']:.0f}", f"{p['no2']:.0f}",
            f"{p['co']:.0f}", f"{p['o3']:.0f}"] for p in R["clustering"]["profiles"]],
          [1.35, 0.6, 0.55, 0.55, 0.5, 0.5, 0.65, 0.5],
          "表 4　四类空气日的平均构成（µg/m³）。" if cn else
          "Table 4. Mean composition of the four day-regimes (ug/m3).")
    figure(FIG / "fig06_clusters.png",
           "图 5　PM2.5–臭氧平面上的城市日，颜色为 K-means 类型。" if cn else
           "Figure 5. City-days in the PM2.5-ozone plane, coloured by regime.", width=5.9)

    h2("4.7　误差结构" if cn else "4.7  Error structure")
    para(
        "R² = 0.74 掩盖了一个事实：模型在最脏的小时上偏低。训练用平方误差、目标取对数，"
        "损失被大量中度污染的小时主导，罕见高值被平均掉。图 6 的 ROC 与图 7 的日序列都显示，"
        "模型能跟上季节节律，却追不上冬季峰值——而那正是预警最需要的时段。"
        if cn else
        "R2 = 0.74 hides a fact: the model is low on the dirtiest hours. Squared error on a log "
        "target is dominated by the many moderately polluted hours, and the rare highs are averaged "
        "away. The ROC in Figure 6 and the daily series in Figure 7 both show the model tracking the "
        "seasonal rhythm but failing to follow the winter peaks, which are exactly the hours a "
        "warning needs.")
    figure(FIG / "fig05_roc.png",
           "图 6　仅用天气的逻辑回归 ROC 曲线。" if cn else
           "Figure 6. ROC of the weather-only logistic model.", width=4.1)
    figure(FIG / "fig07_daily.png",
           "图 7　日均 PM2.5 与 30 日均值。" if cn else
           "Figure 7. Daily mean PM2.5 and its 30-day average.", width=5.8)

    # ---------------- 5 ----------------------------------------------------
    h2("4.8　年度对照" if cn else "4.8  Year by year")
    table(["年份" if cn else "Year", "1–11 月均值" if cn else "Jan-Nov mean",
           "超标小时占比" if cn else "Share > 75"],
          [[y, f"{ann[y]:.1f}", f"{sh[y]*100:.1f}%"] for y in ("2023", "2024", "2025")],
          [1.4, 1.8, 1.8],
          "表 6　年度对照（1–11 月同期，µg/m³）。" if cn else
          "Table 6. Year-by-year comparison over January-November (ug/m3).")
    para(
        "表 6 把三年压成两列：均值只动了 3 µg/m³，超标占比却涨了 5.3 个百分点。2025 年的"
        "上升集中在 1 月，与几次静稳过程吻合；这提示“今年更差”的表述应先经过气象归一化，"
        "再谈治理成效。"
        if cn else
        "Table 6 compresses the three years into two columns: the mean moves by 3 ug/m3 while the "
        "exceedance share rises by 5.3 points. The 2025 increase is concentrated in January and "
        "coincides with several stagnant episodes, which is why 'worse this year' should be "
        "weather-normalised before it is read as a policy signal.")

    h1("5　讨论" if cn else "5  Discussion")
    para(
        "三点值得带出。第一，平均值与尾部走出了不同的轨迹：三年均值停在 45–48，"
        "而超标小时占比从 9.7% 升到 15.0%。只报告年均值的分析会得出“什么都没发生”，"
        "只报告尾部的分析会得出“显著恶化”；两者合起来才是“平台期 + 波动加大”。"
        if cn else
        "Three points are worth carrying out of the data. First, the average and the tail diverge: "
        "the three-year mean sits at 45-48 while the exceedance share rises from 9.7% to 15.0%. A "
        "mean-only analysis would conclude that nothing happened, a tail-only analysis that things "
        "got much worse; together they describe a plateau with larger swings.")
    para(
        "第二，风速是开关，风向只是修饰。静风与大风相差约 3 倍，而方向极差不到 15 µg/m³。"
        "这与北方城市的经验不同，说明南京的污染更多由局地累积决定，区域输送的作用相对较弱。"
        if cn else
        "Second, wind speed is the switch and direction only a modifier. Calm and windy hours differ "
        "by about three times, while the direction range is under 15 ug/m3. This differs from "
        "northern-city experience and suggests that local accumulation dominates in Nanjing, with "
        "regional transport playing a smaller role.")
    para(
        "第三，F1 与 AUC 的落差值得解释而不是隐藏。正类只有 14% 时，任何一个工作点都会牺牲"
        "精确率或召回率；对公共健康预警而言，应该按代价选择阈值，而不是追求一个好看的 F1。"
        if cn else
        "Third, the gap between F1 and AUC deserves explanation rather than concealment. With a 14% "
        "positive class every operating point trades precision against recall; for a public-health "
        "warning the threshold should follow costs, not a flattering F1.")

    para(
        "对运营而言，这套结果给出的分工是：用日历与气象做提前一天的粗筛（AUC 0.88），"
        "用同址气体做当小时的确认（R² 0.74），再用聚类类型决定响应方式——冬季霾靠压减排放与错峰，"
        "夏季臭氧靠交通管理，重度霾启动应急。"
        if cn else
        "For operations the division of labour is: a weather-only screen one day ahead (AUC 0.88), "
        "a same-hour confirmation from co-located gases (R2 0.74), and a regime label to choose the "
        "response -- emission and schedule measures for winter smog, traffic management for summer "
        "ozone, emergency response for severe haze.")
    para(
        "还有一个方法层面的提醒：当目标重尾、正类稀少时，单一指标很容易误导。本文同时报告 "
        "R²、RMSE、AUC 与 F1，并明确它们各自回答什么问题，这比追求某个数字更好看更重要。"
        if cn else
        "One methodological reminder: with a heavy-tailed target and a rare positive class, a "
        "single metric misleads easily. Reporting R2, RMSE, AUC and F1 together, each with the "
        "question it answers, matters more than making any one of them look good.")

    # ---------------- 6 ----------------------------------------------------
    h1("6　局限与未来工作" if cn else "6  Limitations and Future Work")
    para(
        "四点局限：数据是 CAMS 再分析而非单站实测；只有单一格点；没有滞后污染与区域传输；"
        "四类划分是简化（k=4 的轮廓系数仅 0.277）。下一步：加入滞后 PM2.5 与上风向站点，"
        "用滚动起点评估真正的一天前预报，并以分位数损失处理极端过程。"
        if cn else
        "Four limitations: the data are the CAMS reanalysis rather than a single station; there is "
        "one grid point; no lagged pollution or regional transport is included; and the four-regime "
        "split is a simplification (silhouette 0.277 at k = 4). Next steps: add lagged PM2.5 and "
        "upwind-station features, evaluate a true day-ahead forecast with rolling origins, and use a "
        "quantile loss for the extremes.")

    para(
        "还有一个测量层面的提醒：再分析场会平滑掉单站的局地峰值，城区年均偏差通常在 10-20%；"
        "同时，逐小时再分析值在极端过程中的不确定性更大。这意味着本文的 R² 与 AUC 是"
        "“城市尺度”的上界估计，站点级应用需要重新标定。"
        if cn else
        "A measurement caveat: the reanalysis smooths station-level local peaks, with city-mean "
        "biases typically of 10-20%, and hourly reanalysis values are most uncertain during "
        "extreme episodes. The R2 and AUC reported here are therefore city-scale estimates; a "
        "station-level application would need recalibration.")

    # ---------------- 7 ----------------------------------------------------
    h1("7　结论" if cn else "7  Conclusion")
    para(
        f"本文用四种方法挖掘了南京 2023–2025 年的 25,560 条逐小时记录。三年均值停在 45–48，"
        f"但超标小时占比从 9.7% 升到 15.0%。空气是冬季傍晚问题，风速是第一开关"
        f"（{EDA['wind_bin']['(0, 5]']:.0f} 对 {EDA['wind_bin']['(20, 60]']:.0f}）。"
        f"只用天气解释 {w['Gradient boosting']['r2']:.2f}，加入同址气体到 "
        f"{g['Gradient boosting']['r2']:.2f}；预警 AUC {lr['auc']:.2f}。"
        "1,065 天可分为清洁、夏季臭氧、冬季霾与重度霾四类，需要不同的应对。"
        if cn else
        f"We mined 25,560 hourly records from Nanjing between 2023 and 2025 with four methods. The "
        f"three-year mean sits at 45-48, but the exceedance share rose from 9.7% to 15.0%. Air "
        f"quality is a winter-evening problem and wind speed is the switch "
        f"({EDA['wind_bin']['(0, 5]']:.0f} against {EDA['wind_bin']['(20, 60]']:.0f}). Weather alone "
        f"explains {w['Gradient boosting']['r2']:.2f} and the co-located gases lift it to "
        f"{g['Gradient boosting']['r2']:.2f}; warning reaches AUC {lr['auc']:.2f}. The 1,065 days "
        "split into clean, summer-ozone, winter-smog and severe-haze regimes, each calling for a "
        "different response.")

    # ---------------- refs -------------------------------------------------
    h1("参考文献" if cn else "References")
    for ref in [
        "Breiman, L. (2001). Random forests. Machine Learning, 45(1), 5-32.",
        "Chen, T. and Guestrin, C. (2016). XGBoost: a scalable tree boosting system. KDD, 785-794.",
        "Hoerl, A. E. and Kennard, R. W. (1970). Ridge regression. Technometrics, 12(1), 55-67.",
        "Inness, A. et al. (2015). The CAMS reanalysis of atmospheric composition. ACP, 19, 3515-3556.",
        "Rousseeuw, P. J. (1987). Silhouettes. Journal of Computational and Applied Mathematics, 20, 53-65.",
        "Zhang, S. et al. (2017). Cautionary tales on air-quality improvement in Beijing. "
        "Proc. R. Soc. A, 473(2205), 20170457.",
        "Zheng, Y., Liu, F. and Hsieh, H.-P. (2013). U-Air. KDD, 1436-1444.",
        "Open-Meteo (2025). Air Quality and Historical Weather APIs. https://open-meteo.com",
    ]:
        p = doc.add_paragraph()
        pf = p.paragraph_format
        pf.space_after = Pt(2)
        pf.left_indent = Inches(0.2)
        pf.first_line_indent = Inches(-0.2)
        pf.line_spacing = 1.1
        font(p.add_run(ref), body, 8.5)

    h1("附录　变量与复现" if cn else "Appendix  Variables and reproduction")
    table(["变量" if cn else "Variable", "单位" if cn else "Unit",
           "范围 / 说明" if cn else "Range / note"],
          [["PM2.5", "ug/m3", "1 - 296"], ["PM10", "ug/m3", "2 - 420"],
           ["SO2", "ug/m3", "0 - 200"], ["NO2", "ug/m3", "1 - 200"],
           ["CO", "ug/m3", "100 - 6000"], ["O3", "ug/m3", "0 - 300"],
           ["temperature_2m", "degC", "-12 - 40"],
           ["relative_humidity_2m", "%", "10 - 100"],
           ["surface_pressure", "hPa", "990 - 1040"],
           ["wind_speed_10m", "km/h", "0 - 50"],
           ["wind_direction_10m", "deg", "0 - 360"]],
          [2.0, 0.9, 1.8],
          "表 A1　变量、单位与取值区间。" if cn else "Table A1. Variables, units and ranges.")
    para(
        "复现步骤：从 Open-Meteo 的 air-quality 与 archive 两个接口各下载一份 CSV"
        "（纬度 32.06、经度 118.80，2023-01-01 至 2025-11-30，Asia/Shanghai，format=csv），"
        "分别命名为 aq.csv 与 weather.csv 放入 data/；依次运行 run_experiments.py、"
        "make_figures.py、make_deck.py、make_report.py 即可重建全部结果。"
        if cn else
        "Reproduction: download one CSV from the Open-Meteo air-quality endpoint and one from the "
        "archive endpoint (latitude 32.06, longitude 118.80, 2023-01-01 to 2025-11-30, "
        "Asia/Shanghai, format=csv), save them as aq.csv and weather.csv under data/, then run "
        "run_experiments.py, make_figures.py, make_deck.py and make_report.py in turn.")

    out = OUT / ("Nanjing_PM25_Report_CN.docx" if cn else "Nanjing_PM25_Report_EN.docx")
    doc.save(out)
    print("saved", out)


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else "en")
