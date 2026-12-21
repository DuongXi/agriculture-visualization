# Vietnam Rice Yield Forecasting: Research and Lakehouse Plan

**Document structure**

```text
1. Purpose and research target
   ├─ Field-season example
   └─ What the Vietnam research establishes
2. User actors
3. Data collection
   └─ How the input groups relate to rice growth
4. Methodology
   ├─ 4.1 Prediction contract
   ├─ 4.2 Lakehouse data path
   ├─ 4.3 Point-in-time features and leakage control
   ├─ 4.4 Baselines, evaluation, and uncertainty
   └─ 4.5 Release gates
5. Module responsibilities and task assignment
6. Conclusion
7. References
```

## 1. Purpose and research target

This document proposes a field-level rice-yield forecasting study for Vietnam and describes how the existing data-pipeline repository can support it. A **lakehouse** is shared, versioned storage for original records, cleaned records, and analysis-ready datasets. It lets a reviewer trace a forecast back to the information available when it was issued. This is a research and implementation plan; the repository does not yet contain a validated rice-yield model.

The research question is: **Can field-level soil, weather, cultivation, and satellite observations available during a rice season predict harvested yield in tonnes per hectare, and which factors are most associated with forecast differences?** This is a regression task because the target is a continuous quantity. A grower can plan harvest and storage, a buyer can plan procurement, and a processor can plan capacity. Each forecast must state its issue date, expected harvest date, predicted yield in tonnes per hectare, projected production in tonnes, uncertainty interval, and data coverage.

The first engineering milestone is a reliable field-monitoring data path. The forecasting milestone follows when verified field boundaries, crop seasons, harvest mass and area, and historical inputs are available. Synthetic sensor records can demonstrate ingestion and replay, but they cannot establish forecast accuracy. The existing crop-recommendation workbook contains crop labels rather than field-season yield outcomes, so it cannot train or validate this forecast.

### A field-season example (illustrative, not a model result)

Imagine Field 17, a two-hectare rice field planted on 1 June. By 1 August, the farm has recorded its soil conditions, rain and temperature, completed irrigation and fertilizer work, and usable satellite observations. A future model uses only those records to estimate **5.5 tonnes/ha**, or **11 tonnes** for the two hectares, with an illustrative **9.6–12.4 tonne** planning range. The buyer plans transport for a range of outcomes instead of assuming exactly 11 tonnes. At harvest on 15 September, the farm verifies 10.6 tonnes from two hectares, or 5.3 tonnes/ha. The forecast error is 0.2 tonnes/ha; this one example says nothing about overall model accuracy. Sections 3 and 4 describe how Field 17's records would become a dated forecast and, later, an evaluation result.

### What the Vietnam research establishes

Studies in the Mekong Delta report that rice response to [NPK differs among soil groups](https://ctujsvn.ctu.edu.vn/index.php/ctujsvn/article/view/3718) and compare yields under [different crop-establishment practices](https://www.ricetoday.irri.org/an-assessment-of-irrigated-rice-cultivation-with-different-crop-establishment-practices-in-vietnam/). [Jiang et al.'s climate-change study](https://cenres.ctu.edu.vn/images/upload/news/Bantin/20018/06/Jiang-et-al.---2018---Future-changes-in-rice-yields-over-the-Mekong-River-Delta-due-to-climate-changeAlarming-or-alerting.pdf) models future rice yields under rain-fed and irrigated conditions using daily weather and climate projections; it addresses long-term scenarios rather than this project's dated field forecasts. The [RIICE Vietnam work](https://www.ricetoday.irri.org/mapping-and-monitoring-the-rice-crop-in-vietnam-experience-using-riice-technologies/) demonstrates satellite-based rice-area and yield estimation. Together, these motivate the data groups in Section 3. They do not establish that a combined model built from this repository will outperform a simple historical-yield forecast on future field-seasons. That is the question this study will test.

## 2. User actors

| Actor | Decision supported | Information needed |
|---|---|---|
| Rice grower or farm manager | Plan field inspections, harvest labor, storage, and irrigation review | Field condition trends, growth stage, forecast yield and range, source freshness |
| Rice buyer or trader | Plan purchases and logistics before harvest | Expected paddy tonnes by field and season, forecast date, uncertainty range |
| Processor | Plan intake and production capacity | Aggregated expected tonnes by harvest period, crop variety, and confidence range |
| Agronomist | Review field conditions and implausible forecasts | Soil, weather, management, imagery, and harvest evidence with quality flags |
| Data engineer or model owner | Publish traceable data and monitor errors | Source lineage, validation results, feature snapshots, model version, actual-versus-predicted yield |

The dashboard may show current conditions before a yield model is ready. A forecast is displayed only after the data and evaluation gates in Section 4 pass; otherwise it reports `insufficient_evidence` or an explicitly labelled baseline.

## 3. Data collection

Collect source records at their original spatial and time resolution, then link them using stable `farm_id`, `field_id`, and `crop_season_id`. The initial research geography is Vietnam; choose a specific rice-growing region and varieties before setting sampling cadence or agronomic thresholds. The links in this table concern rice production in Vietnam.

| Group | Link reference | Fields and units | Why it matters for rice yield |
|---|---|---|---|
| Field and soil profile | [Can Tho University: NPK response across Mekong Delta rice soils](https://ctujsvn.ctu.edu.vn/index.php/ctujsvn/article/view/3718); [Can Tho University: rice-soil properties in Vinh Long](https://qldiem.ctu.edu.vn/ql/docgia/tacgia-78393/baibao-86939.html) | Field polygon and CRS (coordinate reference system for the map); soil texture, pH, organic matter (%), N/P/K (laboratory-reported unit), sample depth (cm), soil moisture (m³/m³ or % with method) | Soil water retention, acidity, and nutrient supply can constrain growth. Differences among alluvial, acid-sulfate, and saline soils can change the response to fertilizer. |
| Observed crop and harvest data | [IRRI/MARD: RIICE rice area, season, and yield in Vietnam](https://www.ricetoday.irri.org/mapping-and-monitoring-the-rice-crop-in-vietnam-experience-using-riice-technologies/); [IRRI/MARD: RiceMoRe production monitoring](https://ghgmitigation.irri.org/resources/mrv-toolbox/ricemore) | Variety; planting and harvest dates; planted area and harvested area (ha); paddy production (kg or tonnes); grain moisture (%); derived yield (tonnes/ha) | Verified harvested paddy mass and area define the training outcome. Planting date aligns observations to growth stage; planted area supports projected total production. |
| Cultivation and management | [IRRI: crop-establishment trials in the Mekong Delta](https://www.ricetoday.irri.org/an-assessment-of-irrigated-rice-cultivation-with-different-crop-establishment-practices-in-vietnam/); [Can Tho University: NPK response in Mekong Delta rice](https://ctujsvn.ctu.edu.vn/index.php/ctujsvn/article/view/3718) | Planting method; seed rate (kg/ha) or density (plants/ha); rotation; irrigation (m³ or mm); fertilizer N/P/K (kg nutrient/ha with chemical basis); application date; treated area (ha); observed growth stage | Establishment, water, and nutrient amount and timing affect crop growth. Actual operations help explain differences between fields facing similar soil and weather conditions. |
| Climate and weather | [Jiang et al.: future rice yields and climate in the Mekong Delta](https://cenres.ctu.edu.vn/images/upload/news/Bantin/20018/06/Jiang-et-al.---2018---Future-changes-in-rice-yields-over-the-Mekong-River-Delta-due-to-climate-changeAlarming-or-alerting.pdf); [Can Tho University: rain and wind lodging in Vietnamese rice](https://coa.ctu.edu.vn/khuyen-nong-khct/532-nguyen-nhan-va-bien-phap-han-che-do-nga-lua-trong-mua-mua.html) | Daily Tmin/Tmax (°C), precipitation (mm), solar radiation (MJ/m²/day), wind speed (m/s), relative humidity (%); observation time and forecast issue/valid times | The study uses these six weather variables and shows that yield response to projected climate differs between rain-fed and irrigated rice. Rain and wind can also cause lodging. These results motivate weather and irrigation context, but scenario projections are not field-level training labels. |
| Satellite or drone | [IRRI/MARD: RIICE satellite rice monitoring and yield estimation in Vietnam](https://www.ricetoday.irri.org/mapping-and-monitoring-the-rice-crop-in-vietnam-experience-using-riice-technologies/) | Sensor and product; acquisition time; spatial resolution (m); NDVI (a vegetation-greenness index, unitless); optional LAI (leaf area index, m² leaf/m² ground); cloud/shadow mask; usable-pixel fraction (%) | The canopy time series can indicate establishment and growth. Radar can locate rice area and season timing when clouds limit optical imagery. NDVI is a proxy whose value for forecasting must be tested against harvest records. |

For every record, retain source ID, event or acquisition time, ingestion time, earliest availability time, location, unit, schema version, and quality status. Preserve raw files and corrections. Separate **observed weather** from provider forecasts and keep each forecast's issue time. Keep planned management actions separate from completed actions.

A yield label is verified harvested paddy mass divided by verified harvested area, expressed in tonnes/ha on a documented moisture basis. Reconcile harvest lots without double-counting area, and flag partial harvests, mixed varieties, missing moisture readings, and implausible mass or area. A forecast of total tonnes uses the harvestable-area estimate available *when the forecast is issued*, never the eventual harvested area. Regional production statistics provide context, not field-level labels.

For Field 17, the 1 June planting record fixes the season start. The 1 August forecast uses soil samples, completed operations, weather observations, and images already available by that date. The later 10.6-tonne harvest record becomes an evaluation label; it cannot be an input to the 1 August forecast.

### How the input groups relate to rice growth

- **Soil:** texture, pH, nutrients, salinity where measured, and soil moisture influence rooting, available water, and nutrient uptake.
- **Weather and climate:** temperature and solar radiation affect development and grain filling; rain and wind can create water stress, flooding, or lodging. The relevant effect depends on the growth stage and whether irrigation is available.
- **Cultivation and management:** variety, planting date and density, irrigation, and fertilizer change the conditions in which the crop grows. Record completed operations and their timing, not only planned actions.
- **Satellite or drone observations:** NDVI and related canopy measures describe observed vegetation development or stress. They are indicators of crop condition, not treatments that directly change yield.

A predictive model can estimate associations and compare the added value of each group on unseen seasons. It cannot by itself prove that changing fertilizer, irrigation, or another practice will cause a particular yield change; that requires a suitable causal study or field trial.

## 4. Methodology

### 4.1 Prediction contract

One prediction covers one field, one rice season, and one **forecast-as-of date** (`field_id × crop_season_id × forecast_as_of`) for a specified variety. Agree on useful checkpoints, such as 30, 60, and 90 days after planting and a pre-harvest date. Record actual or estimated growth stage and expected time to harvest. Train and report results separately by region, variety, stage, and lead time when sample sizes allow.

### 4.2 Lakehouse data path

The repository already has Kafka, Spark, Airflow, MinIO, validation examples, dashboards, and MLflow, but its current producer and transformations are generic demonstrations. The lakehouse keeps three readable stages: **Bronze** preserves what each source actually sent, **Silver** records cleaned values and rejected rows, and **Gold** publishes field summaries and dated model inputs. For Field 17, this separation allows someone to check whether its 1 August forecast used a valid soil reading or an incorrectly mapped sensor. Adapt the repository in the following order:

1. Register farms, field polygons, devices, rice seasons, and units. Publish field-aware sensor events with stable event IDs and event times through Kafka.
2. Store immutable sensor, soil, farm, management, weather, harvest, and imagery payloads in MinIO Bronze. Preserve source and ingestion metadata; quarantine invalid records with a reason.
3. Use Spark and scheduled Airflow jobs to normalize units and timestamps, deduplicate events, validate geometry and area, and create Silver tables such as `field_observations`, `soil_samples`, `weather_observations`, `weather_forecasts`, `management_events`, `field_ndvi_observations`, and `harvest_yield_labels`.
4. Create Gold field-condition summaries for the monitoring milestone. For forecasting, create a versioned `field_season_features` **snapshot**: the exact set of model inputs that was available at each forecast date. Store `yield_forecasts` with model and feature versions.
5. Test table writes, replay, checkpoints, quality reconciliation, and recovery against the chosen MinIO lakehouse table format before relying on it for historical training data.

### 4.3 Point-in-time features and leakage control

Join soil by field, sampling depth, and date; weather by location and valid time; management by completed operation time; and imagery by field polygon and acquisition time. A **feature** is a model input, such as rainfall accumulated by 1 August. It may enter a forecast snapshot only if **both its measurement time and its actual availability time** are no later than `forecast_as_of`. Weather forecasts also require an issue time no later than the cutoff. Using information that only became known later is **data leakage**: it would make a historical test look better than a real forecast. Never use the season's final NDVI peak, final harvested area, post-harvest corrections, or future reanalysis as inputs to an earlier forecast.

Build stage-aware summaries: rain and temperature to date, heat/dry spells, soil moisture trend, nutrient status, completed irrigation and fertilizer applications, and valid NDVI observations to date. Store source coverage and missingness alongside every feature. Join harvest labels only to offline training and evaluation snapshots after harvest.

### 4.4 Baselines, evaluation, and uncertainty

Start with the historical median yield for the same rice region and season, followed by a weather-only regression. Compare a regularized linear model and a tree-based model on identical frozen snapshots. Add soil, management, and imagery feature families one at a time; retain them only when they improve held-out performance.

**Hold out** later seasons: keep them unseen while building the model, then use them for the final test. If enough data exist, also test on separate farms or regions. Keep every checkpoint from the same field-season in one split. Fit missing-value rules and tune models using training data only. Report mean absolute error (MAE: average size of mistakes) and root mean squared error (RMSE: a measure that weighs large mistakes more), both in tonnes/ha, plus signed bias, sample count, and missing-source coverage. For a stated 90% forecast range, **interval coverage** is the share of actual harvests that fall inside it; report this by region, stage, and lead time. Compare against the historical-median baseline using uncertainty intervals grouped by field-season. A random row split does not establish deployment performance.

### 4.5 Release gates

1. Obtain documented, verified field-season harvest labels and area for the chosen Vietnamese rice region.
2. Reconstruct point-in-time feature snapshots and audit representative rows for future-data leakage.
3. Demonstrate out-of-time performance against the historical-yield baseline, including subgroup errors and interval coverage.
4. Pilot advisory forecasts for a future season and compare them with actual harvests.
5. Monitor source freshness, missingness, model bias, and drift; return `insufficient_evidence` when coverage or domain checks fail.

The field-monitoring milestone can be demonstrated with synthetic records and a dashboard before these forecast gates pass. It must show source-to-Bronze-to-Silver-to-Gold traceability, deduplication on replay, quarantine reasons, and checkpoint recovery.

**Provisional pilot targets, to agree with growers and buyers before evaluation:** issue useful forecasts at least 30 days before harvest; achieve MAE at most 0.75 tonnes/ha and at least 15% lower than the historical-median baseline; produce a usable forecast for at least 80% of eligible field-seasons; and have 85–95% of actual yields fall within the stated 90% intervals. These numbers are proposed decision thresholds, not achieved results or universal agronomic standards. Define eligibility, harvest measurement rules, subgroup minimum sizes, and the cost of underestimating or overestimating supply with users before freezing the test; report a failed gate rather than changing the target after seeing holdout results.

## 5. Module responsibilities and task assignment

Divide work into four modules, each with one accountable owner. Owners, reviewers, and due dates remain **TBD** until the group assigns members. The shared goal is a reproducible flow from accessible source data to a decision-focused BI report and an evaluated model.

**Scope checkpoint:** this plan studies **rice-yield regression** and the contribution of soil, weather, cultivation, and imagery inputs. Data collection, missing observations, source coverage, and data fusion are methodological concerns within that task. Classification and class-imbalance experiments are outside this plan. The existing crop-label workbook does not supply field-season yield labels; the monitoring pipeline and forecast experiment remain separate deliverables until their data requirements are met.

### 5.1 Work modules

| Module | Main responsibility | Required outputs | Completion check |
|---|---|---|---|
| 1. Data collection and integration | Verify dataset access, provenance, permissions, units, harvest outcomes, geography, time coverage, and join keys. Profile missingness and yield distributions; document how soil, weather, management, and imagery can be combined. | Source register, data dictionary, feasibility report, original-data audit, and integration specification. | Distinguish accessible records from research references. Demonstrate joins on real keys; report unmatched records and unavailable sources. |
| 2. Data management and quality assurance | Preserve raw records; implement cleaning, validation, deduplication, unit normalization, versioned storage, and traceability through Bronze, Silver, and Gold. | Reproducible transformations, quality report, quarantine records, version manifest, and analysis-ready tables. | Reconcile row counts between stages, explain changes and rejections, and demonstrate replay without duplicate outputs. |
| 3. Data visualization and BI reporting | Translate validated data and model results into report pages tied to named users, questions, and operational decisions. | BI report with data-quality, field-condition, and model-evaluation pages; metric definitions and a short findings narrative. | Every visual states its user and decision, identifies data freshness and coverage, and reconciles with the underlying tables. Display forecasts only after the release gates pass. |
| 4. Prediction and machine learning | Define field-season yield labels; build historical-yield baselines; compare missing-data treatments, feature groups, fusion approaches, and regression models. | Split manifest, reproducible experiments, model and feature versions, evaluation report, and prediction exports for BI. | Keep preprocessing inside training folds, prevent leakage, compare methods on the same evaluation records, and report errors and limitations alongside improvements. |

### 5.2 Assignable task checklist

Each task owner maintains its status as `not_started`, `in_progress`, `blocked`, or `done`, with a link to the output. A blocked task records the missing input and the person responsible for resolving it.

| Task ID | Task | Owner | Depends on | Reviewable evidence |
|---|---|---|---|---|
| COL-01 | Inventory available datasets and verify access, provenance, permissions, and labels | TBD | None | Source register with access status and known limitations |
| COL-02 | Audit missing values, duplicates, ranges, coverage, and the distribution of verified yield labels | TBD | COL-01 | Original-data profile; distinguish measured problems from simulated experiments |
| COL-03 | Define source schemas and test integration keys and source coverage | TBD | COL-01 | Data dictionary, sample joins, and unmatched-record report |
| ML-01 | Freeze the rice-yield regression target, forecast dates, primary user, label definition, and evaluation plan | TBD | COL-01, COL-02 | Feasibility decision documenting verified field-season mass and area labels |
| MGT-01 | Preserve raw inputs and create versioned storage and validation rules | TBD | COL-03 | Raw-data manifest, checksums, schemas, and validation output |
| MGT-02 | Build cleaned and integrated tables with quality flags and lineage | TBD | MGT-01 | Reproducible transformation scripts and reconciliation report |
| ML-02 | Freeze suitable splits and implement a baseline with training-only preprocessing | TBD | ML-01, MGT-02 | Split manifest, baseline metrics, and leakage checks |
| ML-03 | Compare missing-data methods, single-source/group versus fused models, and regression baselines | TBD | ML-02 | Comparable experiment table with MAE, RMSE, bias, interval coverage, and declared simulation settings |
| BI-01 | Build source-coverage, missingness, and data-quality report pages | TBD | MGT-02 | BI pages checked against the quality report |
| BI-02 | Add model comparisons and decision-focused result pages | TBD | ML-03, BI-01 | Versioned metrics and predictions, visual use cases, and findings narrative |
| ALL-01 | Review the complete submission against the leader's requirements | All owners | BI-02 | Requirement checklist, reproducibility instructions, limitations, and final presentation |

### 5.3 BI report use cases

| Report page | Primary user | Question answered | Decision supported |
|---|---|---|---|
| Data availability and quality | Data engineer / analyst | Which sources, fields, or features are missing, stale, or invalid? | Prioritize collection and repair; withhold unsupported outputs |
| Field conditions, if field-linked records are available | Grower / agronomist | Which fields show unusual condition trends with adequate evidence? | Prioritize inspection and agronomic review |
| Missingness and fusion experiments | Model owner / analyst | Which approach remains useful as observations become incomplete? | Select a method and define minimum coverage or abstention rules |
| Yield distribution and forecast errors | Analyst / agronomist | Which seasons, regions, or yield ranges have few labels or large errors? | Target harvest-data collection, diagnose bias, and decide where forecasts need review |
| Yield forecast and actuals, only after forecast gates pass | Buyer / farm manager | What production range is expected, and how did earlier forecasts perform? | Plan harvest logistics and procurement with uncertainty visible |

### 5.4 Handoffs and delivery sequence

1. **Feasibility:** collection and ML owners agree on available data and a defensible target before model construction. If labels are unavailable, record the blocker and deliver monitoring without claiming predictive accuracy.
2. **Managed data:** the management owner publishes versioned tables, quality flags, and source lineage. The ML owner fixes season/farm splits before fitting imputers or tuning; the BI owner can build data-audit pages in parallel.
3. **Analysis:** the ML owner exports dataset version, split, forecast date, model version, feature groups, sample counts, and regression metrics. Mark any simulated missingness explicitly. Keep final-test results separate from tuning decisions.
4. **Presentation:** the BI owner connects findings to user decisions. All owners verify that source claims, transformations, charts, and model claims agree and that the final submission addresses collection, management, analysis, and visualization.

## 6. Conclusion

The repository has a useful foundation for a Vietnam rice lakehouse, but the forecast depends first on **verified field-season harvest labels**, field boundaries, crop calendars, and historical inputs that can be reconstructed at each forecast date. The immediate build is a traceable monitoring pipeline plus a harvest-label and feature-snapshot contract. Only a later-season holdout can support a claim that the combined soil, weather, management, and satellite data improve yield forecasts over a simple historical baseline.

## 7. References

The data-collection table links each group to Vietnam-specific rice evidence. The principal sources are:

- [Can Tho University: NPK for rice across major Mekong Delta soil groups](https://ctujsvn.ctu.edu.vn/index.php/ctujsvn/article/view/3718).
- [Can Tho University: rice-soil properties in Vinh Long](https://qldiem.ctu.edu.vn/ql/docgia/tacgia-78393/baibao-86939.html).
- [IRRI/MARD: RIICE rice mapping and yield estimation in Vietnam](https://www.ricetoday.irri.org/mapping-and-monitoring-the-rice-crop-in-vietnam-experience-using-riice-technologies/).
- [IRRI/MARD: RiceMoRe rice-production monitoring in Vietnam](https://ghgmitigation.irri.org/resources/mrv-toolbox/ricemore).
- [IRRI: Mekong Delta rice-establishment field trials](https://www.ricetoday.irri.org/an-assessment-of-irrigated-rice-cultivation-with-different-crop-establishment-practices-in-vietnam/).
- [Can Tho University-hosted study: climate change and Mekong Delta rice productivity](https://cenres.ctu.edu.vn/images/upload/news/Bantin/20018/06/Climate-change-impacts-on-rice-productivity-in-the-Mekong-River-Delta.pdf).
- [Jiang et al.: Future changes in rice yields over the Mekong River Delta due to climate change—Alarming or alerting?](https://cenres.ctu.edu.vn/images/upload/news/Bantin/20018/06/Jiang-et-al.---2018---Future-changes-in-rice-yields-over-the-Mekong-River-Delta-due-to-climate-changeAlarming-or-alerting.pdf) — long-term DSSAT climate scenarios, not field-level forecast labels.
- [Can Tho University: rain, wind, and rice lodging](https://coa.ctu.edu.vn/khuyen-nong-khct/532-nguyen-nhan-va-bien-phap-han-che-do-nga-lua-trong-mua-mua.html).
