# Presentation story: from rice records to a trusted warehouse answer

**Audience:** beginners who have not used a data warehouse.  
**Length:** about 8–10 minutes, plus an optional 3-minute demo.  
**Main message:** The project preserves source evidence, checks and combines it, then publishes one traceable set of rice production, climate, and quality results.

This presentation describes the **current synthetic rice reference pipeline**. The [broader project outline](rice-data-warehouse-table-of-contents.md) proposes three real APIs, historical analysis, and more Gold products; those are future work. The older order/sensor demonstration in the root README is a separate example.

## One sentence to open with

> “If two sources disagree about rice production and weather arrives at a different time, how can an analyst trust the final chart?”

Then tell the audience that the presentation follows **one province, one year, and one rice season** from its original record to the published answer. Introduce each technology only when that record reaches it.

## The story flow

```mermaid
flowchart LR
    A["Question: what happened to rice production?"] --> B["Original rice record and weather events"]
    B --> C["Bronze: keep the originals"]
    C --> D["Silver: check, standardize, and describe quality"]
    D --> E["Gold: publish one consistent release"]
    E --> F["Dashboard: answer with units and context"]
    F --> G["Evidence: replay, rejection, and limits"]
```

| Slide | Headline and visual | What to say in plain language |
|---|---|---|
| 1. The question | **“Can we trust this rice yield?”** Show a province, year, season, area, production, and weather observation. | “A number alone is not enough. We need to know where it came from, what it means, and whether the observations cover the season.” |
| 2. The starting point | **Two kinds of input:** a rice CSV and incoming weather events. | “The reference has two synthetic rice records. Weather events arrive separately through Kafka. The real source APIs described in the project plan are not connected yet.” |
| 3. Keep evidence | **Bronze = original evidence.** Show the CSV and weather event entering MinIO. | “Before changing a value, we save what arrived. A checksum and source version let us find the exact input again.” |
| 4. Make records comparable | **Silver = checked detail.** Show area in hectares, production in tonnes, yield in tonnes per hectare, plus a quality flag. | “Spark converts and validates the rice rows. Accepted weather observations are stored separately; invalid records go to quarantine. Silver is stored as MinIO objects and PostgreSQL tables.” |
| 5. Combine carefully | **Match province and season.** Show weather observations aligned to the rice season window. | “We only attach weather observations that match the province and time window. A few measurements are labelled partial observations; they do not prove full-season rainfall.” |
| 6. Publish an answer | **Gold = one published release.** Show PostgreSQL dimensions, production, climate, quality, and regional summary views. | “The warehouse builds the results, checks the totals, then moves a release pointer. Readers see one coherent version rather than a mixture of old and new rows.” |
| 7. Show the result | **Dashboard and example numbers.** Show the local warehouse page and regional summary. | “The two synthetic rows total 1,800 hectares and 10,000 tonnes. The combined yield is 10,000 ÷ 1,800 = about 5.56 tonnes per hectare. We divide the totals; we do not average the two yields.” |
| 8. Prove and qualify | **What happens on replay or bad input?** Show one pass and one intentional rejection. | “Replaying the same input does not duplicate the published facts. A bad required rice record is rejected, and the previous release remains visible. This proves behavior for the reference fixture, not historical accuracy or real API coverage.” |

## A short spoken transition between slides

“The original record is safe in Bronze. Silver makes it consistent and records what passed. Gold combines selected Silver records into a published release. The dashboard reads that release. If a step fails, we can trace back to the source and keep the last good answer.”

## Optional live demo

Run these from the repository root **only in a disposable local reference environment**. The verifier starts services, emits synthetic weather events, runs the manual Airflow DAG, and restarts streaming; it changes local test state.

```bash
make deploy-config
make deploy-core
make deploy-verify
make warehouse
```

Open <http://127.0.0.1:8000>. Point first to the published release, then to the production, climate, and quality tabs. Show `region_summary` and explain its units. The dashboard reads the current PostgreSQL Gold release. Snowflake is an explicitly configured external publication target and is not read by this local page.

If a live demo is impractical, use screenshots of the dashboard and the verifier's JSON `PASS` records. Label them with the run date and environment. Do not present an unrun command as test evidence.

## Ending: what the project proves and what comes next

The reference demonstrates a traceable route from synthetic inputs through Bronze, Silver, and Gold to a read-only result. It has checks for bad inputs, replay, totals, and a stable published release. The [verification guide](implementation-and-verification.md) lists exactly what each check establishes.

The next chapter needs confirmed contracts for the proposed real APIs, source-specific mappings, province and season alignment, historical coverage checks, and the remaining Gold products. The [methodology guide](methodology.md) explains those steps. Do not claim real 1995–2024 coverage, hazard loss estimates, or prediction accuracy from the current fixture.

## Presenter glossary

| Term | Beginner explanation |
|---|---|
| Bronze | A stored copy of what the source sent. |
| Silver | Checked records with consistent names, units, and keys. |
| Gold | Published tables and views ready to answer a defined question. |
| Data warehouse | A database organized for reliable analysis and reporting. |
| Release | One selected version of the published results. |
| Replay | Running the same input again to check that results stay consistent. |
| Quarantine | Keeping a rejected record and its reason without mixing it into accepted results. |

**Source reading:** [modular deployment](MODULAR_DEPLOYMENT.md), [warehouse and reporting](methodology/warehouse-and-reporting.md), [migration inventory](MIGRATIONS.md), and the [synthetic fixture](../src/tests/fixtures/rice_pipeline/README.md).
