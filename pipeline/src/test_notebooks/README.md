# Rice and weather notebook walkthrough

Open the notebooks with a Python 3.11 Jupyter kernel with pandas, NumPy and requests. Run all cells in each notebook in order, starting at the repository root or this folder. Each notebook works in a fresh kernel. Files pass between steps through the ignored `work/` directory.

| Step | Question | Result |
|---|---|---|
| [01 · Data sources](01_data_sources.ipynb) | Where do rice and weather observations come from? | Two synthetic harvests and a daily weather response |
| [02 · Raw / Bronze](02_raw_bronze.ipynb) | Can we replay the original input? | Exact source bytes and a manifest with source, size and checksum |
| [03 · Silver](03_silver.ipynb) | What does one row mean? | Clean rice by harvest and weather by day, with province and season references |
| [04 · Gold](04_gold.ipynb) | How did yield and rainfall differ between seasons? | Province and season dimensions, rice production and seasonal climate facts |

**Teaching example.** In the offline run, 6,000 tonnes from 1,000 hectares gives 6 t/ha or 60 quintals/ha. Both seasons receive 2 mm of rain per day. Seasonal totals differ because the windows have different lengths. Compare the daily rates before drawing conclusions.

**Scope.** The notebooks use pandas and local CSV files. They do not write to MinIO or PostgreSQL. The API option in 01 downloads NASA POWER and Open-Meteo data for one point. It retains synthetic rice, archives Open-Meteo separately and uses NASA for the Gold calculations. Rerun 02–04 after switching modes. The original 1995–2024 collection target remains unverified.

## Component review

[EnvData.ipynb](../../EnvData.ipynb) combines collection, cached data and independent CSV transformations. [Material.docx](../../Material.docx) defines target tables. [SCHEMAS.md](SCHEMAS.md) lists all 13 Silver and 11 Gold schema tables, including the original Vietnamese notes. Cell numbers below count from zero, including Markdown.

| Original cells | Component | Integration notes |
|---|---|---|
| 3–6, 34 | National environmental and price indicators | FAOSTAT, OWID, World Bank WDI and Pink Sheet. Preserve annual and monthly rows separately. Cell 34 writes `vietnam_national_series_silver.csv`, called `env_national_silver.csv` in Material. |
| 8–19 | Provincial observations | Colab cache restores are optional. The original NASA request covers soil wetness and solar radiation. Notebook 01 adds the temperature, rain and humidity variables required for seasonal climate. The two original DATE_CHUNKS definitions have incompatible tuple lengths. |
| 21–33 | Season and province matching | WGS84 lookup CSV and external `mac.py` are absent. Confirm the province roster, especially northern provinces outside the Red River Delta. |
| 36–42 | Economy and trade | Requires mediated provincial, national and monthly CSVs. Cells 38 and 40 write overlapping outputs. Reconcile mappings before building national and provincial yearly Gold facts. |
| 44 | Events | Requires the events master and province IDs. Keep one event description and separate rows for affected provinces. |
| 46–52 | SoilGrids and soil map | Requires long soil measurements, polygon data and province coordinates. Confirm depth, mask, units and province mapping before joining to Gold. |

## Decisions before a historical run

- **Calendar.** Cells 4 and 21 disagree. The example follows cell 21 and the harvest-year rule in Material. November occurs in both Mekong windows. Confirm the calendar before aggregating across seasons.
- **Keys.** A year and season can recur across provinces. Use province, harvest year and season together. Daily observations also need a location alongside the date.
- **Units.** Material's Silver `yield` is production in thousands of tonnes. The repository's Spark rice transform uses `yield` for tonnes per hectare. Map these explicitly before integrating.
- **Coverage.** Obtain real rice records, historical province IDs and boundary dates. Verify provider units, day boundaries and missing values. The sample ID and unknown validity dates are unsuitable for historical joins.
