# 2. Integrate sources without mixing their meanings

[Methodology index](../methodology.md) · [Next: ETL](etl-components.md)

## Purpose

Integration creates a useful relationship between records. It requires compatible
identifiers, geography, time, units, and row grain. Putting three datasets in the
same database does not establish those relationships.

Current code to read: [rice normalization](../../src/etl/transform/rice.py),
[seasonal transformation](../../src/etl/transform/seasonal.py), and
[warehouse input selection](../../src/etl/extract/warehouse.py).

## Integrating regional rice sources A and B

Normalize each provider independently, then combine accepted rice records into
one selected snapshot. The intended common business key is province boundary
version × statistical year × regional season. Retain source and source-release
identity alongside it. Resolve overlap and provider revisions before summing.

**Current limitation:** `publish_rice_snapshot()` selects one version under the
metadata name `rice`. Running the existing batch once for A and then once for B
would select B's snapshot last; the warehouse does not automatically union the
two independently selected versions. The current fixture avoids that problem
by carrying both regions in one CSV.

The API implementation needs a bundle manifest such as “rice source A version
a1 + rice source B version b1”, a reviewed precedence rule, and a combined
Silver version. If one required source fails, use an explicit publication policy:
block the new bundle or publish a clearly declared partial bundle. Record which
source versions actually contributed.

## Joining environmental source C

| Issue | Required decision | Current reference behavior |
|---|---|---|
| Province names | Reviewed Unicode/name aliases plus stable codes | Trims/collapses whitespace and normalizes Unicode; no complete province crosswalk |
| Administrative changes | Boundary version and historical mapping | Synthetic province dimension only |
| Rice seasons | Region/province-specific calendar and year convention | Uses source `month_start`/`month_end`; year is planting year |
| Cross-year season | Resolve an end month before the start month into the next year | Implemented for the month-window reference |
| Weather location | Station/grid-to-province method with spatial coverage | Events must already contain a `province_code` |
| Weather interval | Define accumulation/averaging periods and valid coverage | Uses event month and equal-weight observation means |
| Different units | Explicit source-to-canonical conversion | Fixture rice units only; no verified provider weather conversions |
| Data availability | Release/availability time and forecast cutoff | Not a complete point-in-time forecasting model |

Full province weather cannot be inferred from one grid point without a documented
method. A region-only series remains regional context. Whole-month reference
windows do not establish actual planting and harvest dates.

## Worked example, using invented values

A normalized rice row is P1 × 2024 × demo season, January–April, 1,000 ha,
6,000 tonnes, 6 t/ha. Environmental observations for P1 in January and February
may contribute to that season. P2 observations and P1 observations in August
do not belong to that window.

If three weather observations match one rice row, aggregate them first and then
join the resulting climate row to production. Joining all raw weather rows
directly and summing rice production would count the same production three times.

## Rules for correct derived measures

- Calculate yield from matching production and area definitions. With production
  in thousand tonnes and area in ha, multiply production by 1,000 before dividing.
- Calculate regional yield as total compatible production divided by total
  compatible area. A simple average of province yields can be misleading.
- Sum rain only over known accumulation intervals; define valid coverage.
- Define the weighting of temperature/humidity means for the source cadence.
- Keep sunshine duration distinct from solar radiation or irradiance.
- Preserve missing values and reasons. Unavailable observations are not zero rainfall.

## Acceptance and repair

Check the expected province-season key count before and after every join, list
unmatched records, and reconcile area/production totals. Add cross-year,
duplicate, missing-weather, and out-of-region examples to
[test_etl.py](../../src/tests/test_etl.py).

When a join is wrong, inspect the mapping and calendar before changing the
warehouse table or dashboard. New boundary/cadence fields may require an
additive schema migration; see [schemas and metadata](schemas-and-metadata.md).
