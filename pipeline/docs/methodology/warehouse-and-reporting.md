# 8. Warehouse and reporting

[Methodology index](../methodology.md) · [Next: quality and repair](quality-replay-and-repair.md)

## From measurements to questions

A fact stores measurements at a declared grain. A dimension describes them.
Here, production facts describe a province, statistical year, and season, with
area, production, and yield. Province, year, and regional-season dimensions
provide labels and context. See [schemas and metadata](schemas-and-metadata.md)
for actual SQL objects and keys.

Gold publication stores versioned rows and a release manifest, then changes
`gold.current_release` inside the PostgreSQL transaction. Public views select
that release. Reports should query these views rather than mixing historical
rows from different releases.

| Published PostgreSQL view | What a row describes | Current limitation |
|---|---|---|
| `gold.gold_rice_production` | Province × year × season production | Synthetic reference data and quality labels |
| `gold.gold_agroclimate_season` | Province × year × season climate aggregate | Sparse observations are partial; month windows are approximate |
| `gold.gold_data_quality` | Source × province × year quality summary | Fixture assumptions; not a complete source audit |
| `gold.region_summary` | Region × year summary | Depends on the selected production release |

For example, this reads the current published production output:

```sql
SELECT province_code, year, season, area, production, yield,
       source_dataset, quality_status, missing_reason
FROM gold.gold_rice_production
ORDER BY province_code, year, season;
```

Production is normalized to tonnes, area to hectares, and yield to tonnes per
hectare. When summarizing, calculate `SUM(production) / SUM(area)` with a zero-area
guard. For invented records of 1,000 ha producing 6,000 t and 800 ha producing
4,000 t, combined yield is 10,000 / 1,800 = approximately 5.556 t/ha. Averaging
the two provincial yields produces a different result.

## Where charts get data

[src/main.py](../../src/main.py) serves the local read-only dashboard and its
output APIs: `/api/summary`, `/api/production`, `/api/climate`, `/api/quality`.
Its page is [frontend/warehouse.html](../../frontend/warehouse.html).

```mermaid
flowchart LR
    V["Published PostgreSQL Gold views"] --> API["Local dashboard HTTP endpoints"]
    API --> PAGE["Browser charts and tables"]
```

These output APIs serve warehouse results. They are different from the external
input APIs that collectors would need to fetch. The dashboard currently queries
PostgreSQL directly. Redis is warmed by ETL but is not read by this dashboard.
An unavailable Redis cache does not remove durable warehouse results.

With `WAREHOUSE_TARGET=snowflake`, publication additionally calls the external
Snowflake loader. PostgreSQL publication still participates in the flow. This
does not redirect the dashboard to Snowflake or provide an atomic transaction
across both databases. Real cloud execution remains unverified.

## Business questions and evidence needed

| Use case / user | Question and supported decision | Data and analysis needed | Current readiness |
|---|---|---|---|
| U1 — Cục Trồng trọt, Sở Nông nghiệp | How did province/season area, yield, and production change in 1995–2024? Detect declining provinces | Comparable historical production, boundary definitions, missingness, trends | Production output exists; verified historical coverage is pending |
| U2 — Nhà hoạch định | How do ĐBSH and ĐBSCL differ in yield, season structure, and stability? Allocate investment | Regional calendars, weighted yields, comparable years, variability | Region/season structure exists; real comparisons remain pending |
| U3 — Cán bộ khuyến nông | Which province/season risks crop failure, and what leads it? Prepare inputs | Defined failure labels, observations available before prediction time, temporal validation | Seasonal features are a foundation; prediction and validation are pending |
| U4 — Bộ Nông nghiệp và Môi trường, ngành thủy lợi | How much production was lost during 2016/2020 drought and salinity, and where? Prioritize protection | Measured hazards, exposure, production history, explicit counterfactual method | Hazard facts and attribution analysis are pending |
| U5 — Ban Phòng chống thiên tai | How did August–September storms, including Yagi 2024, affect the RR Mùa crop? Set warning/harvest actions | Verified events, crop stage, rainfall/water measurements, validated thresholds | Storm data, impact analysis, and calibrated thresholds are pending |
| U9 — Chuyên viên phân tích | Which source/province/year is missing or unreliable? Qualify reports | Expected coverage, revision/provenance tracking, cross-source checks | Quality output exists with fixture assumptions; production rules are pending |

Correlation alone does not estimate disaster-caused losses. A threshold suitable
for operational warnings needs validation against historical outcomes. Reports
must disclose observation coverage, source revisions, release, units, and
boundary/calendar assumptions alongside the story.

## Remaining Gold products

The release manifest marks `gold_rice_production_34`, `gold_hazard_events`,
`gold_ml_features`, `gold_land_use_transition`, and `gold_risk_profile` unavailable.
They need source contracts, SQL definitions, transformations, and acceptance
checks before they can be reported as implemented.

Implement one product at a time: define its business question and grain, add
versioned metadata and migrations, derive it from selected Silver inputs, then
reconcile its published output with a documented example. Do not infer land
conversion, salinity, prices, costs, or warning thresholds from absent inputs.
