# Data

Two raw hourly exports downloaded from [Open-Meteo](https://open-meteo.com/) for Nanjing
(≈32.1° N, 118.8° E), time zone Asia/Shanghai, covering **2023-01-01 00:00 → 2025-11-30 23:00**
(25,560 hours, 1,065 days, no gaps).

| File | API | Provider |
|---|---|---|
| `aq.csv` | Open-Meteo **Air Quality** API (`air-quality-api.open-meteo.com`, hourly `pm2_5,pm10,nitrogen_dioxide,sulphur_dioxide,carbon_monoxide,ozone`) | **CAMS** reanalysis |
| `weather.csv` | Open-Meteo **Archive** API (`archive-api.open-meteo.com`, hourly `temperature_2m,relative_humidity_2m,dew_point_2m,surface_pressure,precipitation,wind_speed_10m,wind_direction_10m`) | **ERA5** |

Both files keep the exact Open-Meteo CSV layout: two metadata lines (latitude, longitude, elevation,
utc_offset_seconds, timezone, timezone_abbreviation), a blank line, then the column header and the
data rows. `src/features.py` reads them with `skiprows=3`.

The air-quality request was made for 32.10° N, 118.80° E and the weather request for 32.09° N,
118.80° E; Open-Meteo snaps each request to the nearest grid point, which is why the coordinate
lines in the two CSV files differ slightly. Both series were joined by timestamp (`time`), one row
per hour.

## Columns after loading (`src/features.py`)

### `aq.csv`

| Original column | Renamed | Unit | Meaning |
|---|---|---|---|
| `time` | `time` | ISO datetime | local hour (Asia/Shanghai) |
| `pm2_5 (µg/m³)` | `pm25` | µg/m³ | fine particulate matter, the modelling target |
| `pm10 (µg/m³)` | `pm10` | µg/m³ | particulate matter ≤ 10 µm |
| `nitrogen_dioxide (µg/m³)` | `no2` | µg/m³ | NO₂ |
| `sulphur_dioxide (µg/m³)` | `so2` | µg/m³ | SO₂ |
| `carbon_monoxide (µg/m³)` | `co` | µg/m³ | CO |
| `ozone (µg/m³)` | `o3` | µg/m³ | O₃ |

### `weather.csv`

| Original column | Renamed | Unit | Meaning |
|---|---|---|---|
| `time` | `time` | ISO datetime | local hour (Asia/Shanghai) |
| `temperature_2m (°C)` | `temp` | °C | air temperature at 2 m |
| `relative_humidity_2m (%)` | `rh` | % | relative humidity at 2 m |
| `dew_point_2m (°C)` | `dew` | °C | dew point at 2 m |
| `surface_pressure (hPa)` | `pres` | hPa | surface pressure |
| `precipitation (mm)` | `rain` | mm | precipitation in the hour |
| `wind_speed_10m (km/h)` | `wspd` | km/h | wind speed at 10 m |
| `wind_direction_10m (°)` | `wdir` | degrees | direction the wind comes **from** (0–360) |

## Derived features (52 in total)

| Block | Count | Encoding |
|---|---:|---|
| hour of day | 24 | one-hot dummies |
| month | 12 | one-hot dummies |
| weekday | 7 | one-hot dummies |
| year | 1 | continuous (2023, 2024, 2025) |
| weather | 6 | temperature, humidity, dew point, pressure, rain, wind speed |
| wind direction | 2 | sin, cos of the angle (avoids the 359°→0° wrap) |
| **Total** | **52** | |

The six pollutants are **not** part of the default design matrix; `features.design(df,
with_pollutants=True)` adds the four gases (SO₂, NO₂, CO, O₃) for the second regression information
set. PM10 is excluded (it contains PM2.5, so it would be near-tautological).

## Quick statistics

- PM2.5: mean 47.5, median 39.8, max 296.2 µg/m³
- Share of hours > 75 µg/m³: 13.7% (all years); > 150 µg/m³: 1.7%
- Missing values after the inner join: **0**

## Provenance, licence and how to cite the providers

These are **reanalysis** products: CAMS for atmospheric composition, ERA5 for meteorology. They are
model fields constrained by observations rather than measurements from a single station; treat
them as city-scale hourly series (typical city-mean biases of 10–20% are noted in the report).

- Open-Meteo: <https://open-meteo.com/> (see their terms of use and attribution guidance)
- CAMS: Copernicus Atmosphere Monitoring Service, ECMWF / Copernicus programme
- ERA5: Copernicus Climate Change Service (C3S) / ECMWF

The files are included unchanged so that every number in `outputs/results.json` can be reproduced.
If you reuse them, keep the attribution above and check the current licence terms of the providers.
