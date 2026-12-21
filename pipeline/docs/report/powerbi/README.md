# Rice season report in Power BI

Use a blank query in Power BI Desktop. Paste [RiceSeasons.pq](RiceSeasons.pq) into the Advanced Editor, adjust the host and port for the Docker deployment and name the query `RiceSeasons`. Use a PostgreSQL account with schema usage and read access to the six referenced Gold objects. Keep credentials in Power BI. Refresh after a successful publication.

Use region, harvest year, season, area basis and quality status as slicers. Show quality status prominently so synthetic releases are visible. Define each measure separately.

```dax
Area ha = SUM(RiceSeasons[area_ha])
Production t = SUM(RiceSeasons[production_t])
Yield t per ha = DIVIDE([Production t], [Area ha])
```

Use a table with province, season, year, prior yield, yield, difference, rainfall days, expected days and coverage. Filter decline to true for the management review. Select one area basis at a time. Use complete_rainfall_mm for rainfall comparisons and keep missing values blank. The partial demo has no complete rainfall totals. Do not sum precipitation across provinces or overlapping seasons.

For the regional trend chart, place harvest year on the horizontal axis and the yield measure on the vertical axis, grouped by region. A historical map requires boundary geometries matched to the province version.
