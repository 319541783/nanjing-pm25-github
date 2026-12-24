# Nanjing PM2.5: Nowcast, Drivers and Early Warning

**A reproducible machine-learning study of 25,560 hourly records (2023–2025) from Nanjing, China.**

<p align="center">
  <img src="figures/fig04_models.png" width="48%" alt="Holdout R² of six regression models, weather-only vs with co-located gases">
  <img src="figures/fig05_roc.png" width="45%" alt="ROC curve of the weather-only logistic warning model">
</p>

<p align="center"><em>Left: six regressions on the independent 2025 test year. Right: ROC of the weather-only logistic model (AUC 0.879).</em></p>

---

## Overview

This project mines three years of hourly air-quality and weather records for Nanjing to answer four
questions:

1. **Has the air improved?** — trends in the level and the tail of PM2.5.
2. **How much can weather explain?** — weather-only regression against regression with co-located gases.
3. **Can dirty hours be flagged in advance?** — weather-only classification of PM2.5 > 75 µg/m³.
4. **What kinds of air days are there?** — clustering of daily pollutant mixes.

Everything was implemented **from scratch in NumPy** — CART, random forest, gradient boosting, ridge
regression, logistic regression, K-means++, PCA, ROC-AUC and silhouette — because the environment had
no scikit-learn. The pipeline was built in four stages:

> **Data engineering → Algorithms → Experiments → Evaluation**

| | |
|---|---|
| **Data** | Open-Meteo: CAMS reanalysis (air quality) + ERA5 (weather), 2023-01-01 → 2025-11-30, Asia/Shanghai |
| **Sample** | 25,560 hourly rows · 1,065 days · 6 pollutants · 7 weather variables · no missing values |
| **Features** | 52 = 24 hour dummies + 12 month dummies + 7 weekday dummies + year + 6 weather + wind direction (sin, cos) |
| **Split** | Train 2023–2024 (17,544 h), test 2025 (8,016 h); the last 10% of training is the validation fold |
| **Models** | CART, random forest (150 trees), gradient boosting (300 trees, depth 6), ridge, logistic (Adam, L2), K-means++, PCA |
| **Target** | Regression: PM2.5 (log scale); Classification: PM2.5 > 75 µg/m³; Clustering: six daily pollutant means |

---

## Key findings

- **A stable average, a worsening tail.** January–November means are **45.0 → 44.4 → 47.9 µg/m³**
  (2023 → 2025), yet the share of hours above 75 µg/m³ rose from **9.7% to 15.0%**.
- **Pollution is a winter-evening phenomenon.** December averages 76 µg/m³; 21:00 averages 61 µg/m³
  against 34 µg/m³ at 15:00.
- **Wind speed is the first meteorological switch.** Below 5 km/h the mean is 70.1 µg/m³; above
  20 km/h it is 23.6 µg/m³. Wind direction ranges only 42–55 µg/m³.
- **Co-located gases nearly double the explained variance.** Weather-only R² is 0.453 (gradient
  boosting); adding SO₂, NO₂, CO and O₃ lifts it to **0.736** (RMSE 18.3 µg/m³).
- **Weather alone ranks dirty hours well.** Logistic regression reaches **AUC 0.879** (accuracy
  0.857) at a validation-tuned threshold of 0.30; F1 is 0.573 because only ~15% of test hours exceed
  the limit.
- **Four kinds of air days** (K-means, k = 4): clean (391 days), winter smog (373), summer ozone
  (222), severe haze (79).

---

## Results

### Regression — independent test year 2025

| Model | Weather-only R² | Weather-only RMSE | + Gases R² | + Gases RMSE | + Gases MAE |
|---|---:|---:|---:|---:|---:|
| Mean baseline | 0.000 | 35.64 | 0.000 | 35.64 | 24.66 |
| Ridge regression | 0.320 | 29.39 | 0.665 | 20.62 | 14.78 |
| Random forest | 0.387 | 27.90 | 0.653 | 20.99 | 13.64 |
| Gradient boosting | **0.453** | **26.36** | **0.736** | **18.33** | **12.31** |

*RMSE / MAE in µg/m³. “+ Gases” adds SO₂, NO₂, CO and O₃ measured in the same hour.*

### Classification — will PM2.5 exceed 75 µg/m³? (weather only)

| Model | AUC | Accuracy | Precision | Recall | F1 | Threshold |
|---|---:|---:|---:|---:|---:|---:|
| Logistic regression | **0.879** | 0.857 | 0.519 | 0.639 | **0.573** | 0.30 |
| Random forest | 0.871 | **0.877** | 0.610 | 0.504 | 0.552 | 0.35 |
| Decision tree | 0.785 | 0.616 | 0.258 | 0.833 | 0.394 | 0.10 |

1,200 of the 8,016 test hours are positive (15.0%). The logistic model at its tuned threshold
catches 767 of them, misses 433 and raises 712 false alarms.

### Clustering — 1,065 days, K-means with k = 4

| Regime | Days | PM2.5 | O₃ | CO | SO₂ |
|---|---:|---:|---:|---:|---:|
| Clean days | 391 | 29.1 | 37.0 | 479 | 27.0 |
| Winter smog | 373 | 57.5 | 30.1 | 888 | 48.7 |
| Summer ozone | 222 | 42.0 | 89.2 | 539 | 27.3 |
| Severe haze | 79 | 107.4 | 16.9 | 1,810 | 84.6 |

*Daily mean concentrations in µg/m³ after standardising the six pollutants. Silhouette at k = 4 is
0.277; higher silhouette values at k = 2 simply separate clean from dirty without the chemistry.*

### Drivers

Permutation importance on the test year for the weather-only logistic model (drop in AUC after
shuffling a feature block, mean of five shuffles): **month 0.182**, **wind speed 0.103**, hour 0.055,
pressure 0.023, wind direction 0.011. The random forest's impurity-based importance agrees on wind
speed (27.5%) and puts month second (12.1%).

---

## Figures

| | |
|---|---|
| ![Three years of monthly means](figures/fig01_years.png) **Monthly means, 2023–2025** | ![Heatmap of mean PM2.5 by hour and month](figures/fig02_heatmap.png) **Mean PM2.5 by hour × month** |
| ![PM2.5 by wind speed and direction](figures/fig03_wind.png) **PM2.5 by wind speed and direction** | ![City-days in PM2.5–ozone plane coloured by regime](figures/fig06_clusters.png) **Four regimes in the PM2.5–O₃ plane** |
| ![Daily mean PM2.5 and 30-day mean](figures/fig07_daily.png) **Daily mean PM2.5, 2023–2025** | ![ROC curve of the weather-only logistic model](figures/fig05_roc.png) **Weather-only logistic ROC (AUC 0.879)** |

All seven source figures live in [`figures/`](figures/).

---

## Repository structure

```
nanjing-pm25/
├── README.md
├── LICENSE                        MIT for the code
├── CITATION.cff
├── requirements.txt
├── data/
│   ├── README.md                  schema, provenance, licence notes
│   ├── aq.csv                     six pollutants, hourly (CAMS reanalysis)
│   └── weather.csv                seven weather variables, hourly (ERA5)
├── src/
│   ├── features.py                loading, 52-feature design, chronological split
│   ├── mllib.py                   all models and metrics in NumPy
│   ├── plotkit.py                 Pillow charting primitives (no matplotlib)
│   ├── run_experiments.py         everything → outputs/results.json + artifacts.npz (~3.5 min)
│   ├── make_figures.py            7 figures → figures/
│   ├── permutation_importance.py  → outputs/permutation_importance.json
│   ├── make_deck.py               the 8-page deck (cn / en)
│   └── make_report.py             the report (cn / en)
├── figures/                       fig01 … fig07 (PNG)
├── outputs/
│   ├── results.json               single source of truth for every reported number
│   ├── permutation_importance.json
│   ├── artifacts.npz              intermediate arrays used by the figures
│   ├── Nanjing_PM25_Report_EN.pdf / .docx
│   ├── Nanjing_PM25_Report_CN.pdf / .docx
│   ├── Nanjing_PM25_Slides_EN_8p.pptx
│   └── Nanjing_PM25_Slides_CN_8p.pptx
└── docs/
    └── speaker_notes_CN.md / .docx
```

---

## Data

| File | Rows | What | Source |
|---|---:|---|---|
| [`data/aq.csv`](data/aq.csv) | 25,560 | PM2.5, PM10, SO₂, NO₂, CO, O₃ (µg/m³), hourly | CAMS reanalysis via Open-Meteo Air Quality API |
| [`data/weather.csv`](data/weather.csv) | 25,560 | 2 m temperature, relative humidity, dew point, surface pressure, precipitation, 10 m wind speed and direction | ERA5 via Open-Meteo Archive API |

Both files are the raw Open-Meteo CSV exports (two metadata lines, one blank line, one header row;
`features.load()` reads them with `skiprows=3`). Coordinates: Nanjing, ≈32.1° N, 118.8° E; time zone
Asia/Shanghai; 2023-01-01T00:00 to 2025-11-30T23:00. After an inner join on the hourly timestamp
there are **no missing values**.

> **Provenance note.** CAMS and ERA5 are reanalyses — model fields constrained by observations —
> not single-station measurements. The series should be read as a city-scale hourly sequence; city
> mean biases are typically 10–20%. This is stated in the reports and in slide 8.

Detailed schema and attribution notes: [`data/README.md`](data/README.md).

---

## Reproduce everything

Tested with Python 3.12, NumPy 2.3, pandas 3.0, Pillow 12.3, python-pptx 1.0, python-docx 1.2.
CPU only; no scikit-learn, no matplotlib, no network access needed (data are included).

```bash
python -m venv .venv
# Windows:  .venv\Scripts\activate
# macOS/Linux:  source .venv/bin/activate
pip install -r requirements.txt

python src/run_experiments.py         # ≈ 3.5 min → outputs/results.json, outputs/artifacts.npz
python src/make_figures.py            # → figures/fig01 … fig07
python src/permutation_importance.py  # → outputs/permutation_importance.json

python src/make_deck.py cn            # → outputs/Nanjing_PM25_Slides_CN_8p.pptx
python src/make_deck.py en            # → outputs/Nanjing_PM25_Slides_EN_8p.pptx
python src/make_report.py cn          # → outputs/Nanjing_PM25_Report_CN.docx
python src/make_report.py en          # → outputs/Nanjing_PM25_Report_EN.docx
```

Notes
- Figures fall back to DejaVu Sans on Linux/macOS; the two decks and the two reports use Segoe UI /
  Microsoft YaHei / SimSun / Times New Roman font names and render best on Windows. The PDFs in
  `outputs/` are committed, so LibreOffice/Word are only needed if you regenerate the documents.
- The deck/report generators read `outputs/results.json` and `figures/`, so run the first three
  commands before regenerating documents.
- All random seeds are fixed; `run_experiments.py` prints its wall time to `runtime_s` in the JSON.

---

## Deliverables

| Deliverable | Files |
|---|---|
| Report (ICML-style, 10 pt Times) | [`outputs/Nanjing_PM25_Report_EN.pdf`](outputs/Nanjing_PM25_Report_EN.pdf) · [DOCX](outputs/Nanjing_PM25_Report_EN.docx) · [中文 PDF](outputs/Nanjing_PM25_Report_CN.pdf) · [中文 DOCX](outputs/Nanjing_PM25_Report_CN.docx) |
| Slides (8 pages, 6 figures) | [`outputs/Nanjing_PM25_Slides_EN_8p.pptx`](outputs/Nanjing_PM25_Slides_EN_8p.pptx) · [中文](outputs/Nanjing_PM25_Slides_CN_8p.pptx) |
| Speaker notes (Chinese) | [`docs/speaker_notes_CN.md`](docs/speaker_notes_CN.md) · [DOCX](docs/speaker_notes_CN.docx) |
| Every number in the report | [`outputs/results.json`](outputs/results.json), [`outputs/permutation_importance.json`](outputs/permutation_importance.json) |

---

## Limitations and honest caveats

- **Reanalysis, not a monitoring station.** CAMS/ERA5 smooth local peaks; city-level bias is
  non-zero. Conclusions are about a city-scale average state, not a specific monitor.
- **One location, one pollutant target.** No spatial transport, no lagged PM2.5, no meteorology
  beyond the surface variables listed above.
- **Classification uses weather only** — deliberately, so it is a genuine early-warning setting.
  Regression with gases is a *nowcast* using co-located measurements, not a forecast.
- **F1 is modest (0.573)** because positives are rare (~15%); AUC measures ranking quality, while
  the operating threshold should be chosen by the cost of misses vs false alarms.
- **Clustering is descriptive.** k = 4 is a compromise between silhouette and chemical
  interpretability, not a uniquely correct number of regimes.

---

## Citation

If you use this code or data, please cite the repository:

```bibtex
@misc{nanjing_pm25_2026,
  title  = {Nanjing PM2.5: Nowcast, Drivers and Early Warning -- A Machine-Learning Study of 25,560 Hourly Records (2023--2025)},
  author = {{319541783}},
  year   = {2026},
  note   = {Course project; code and data on GitHub},
  url    = {https://github.com/319541783/nanjing-pm25-github}
}
```

The author is recorded as the GitHub handle 319541783; edit this BibTeX block, CITATION.cff and LICENSE if you prefer your real name.

---

## License and acknowledgements

- **Code** (everything under `src/`): MIT License, see [`LICENSE`](LICENSE).
- **Data**: obtained from the [Open-Meteo](https://open-meteo.com/) APIs — air-quality data are CAMS
  reanalysis, weather is ERA5 (Copernicus Climate Change Service / ECMWF). They are included here
  for reproducibility and remain subject to the providers' terms and attribution requirements.
- Built with NumPy, pandas, Pillow, python-pptx and python-docx.

---

## 中文摘要

本项目使用南京 2023-01 至 2025-11 的 25,560 条逐小时空气与气象数据（CAMS 再分析 + ERA5），
从零实现七个模型（CART、随机森林、梯度提升、岭回归、逻辑回归、K-means++、PCA）并完成三组实验：
回归、分类与聚类，采用严格的按年时间外推评估（2023–2024 训练、2025 独立测试）。

- **平均稳定、尾部变差**：1–11 月均值 45.0 / 44.4 / 47.9 µg/m³，超标小时占比 9.7% → 15.0%。
- **风是第一开关**：静风 70.1 µg/m³、大风 23.6 µg/m³；风向仅 42–55。
- **可解释份额**：仅天气 R² 0.453（提升树），加入 SO₂/NO₂/CO/O₃ 后 0.736。
- **预警**：仅用天气的逻辑回归 AUC 0.879、F1 0.573（正类约 15%）。
- **四类空气日**：清洁 391 天、冬季霾 373 天、夏季臭氧 222 天、重度霾 79 天。

详细内容见中文报告 [`outputs/Nanjing_PM25_Report_CN.pdf`](outputs/Nanjing_PM25_Report_CN.pdf)
与 8 页中文汇报 [`outputs/Nanjing_PM25_Slides_CN_8p.pptx`](outputs/Nanjing_PM25_Slides_CN_8p.pptx)。
