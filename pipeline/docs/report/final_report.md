# From rice harvest records to a dashboard

**Study area** — Mekong and Red River deltas
**Target period** — 1995–2024
**Report date** — 21 December 2026

## Table of contents

1. [How the system works](#1-how-the-system-works)
2. [From two files to a dashboard](#2-from-two-files-to-a-dashboard)
3. [Airflow coordinates the work](#3-airflow-coordinates-the-work)
4. [Kafka delivers the files](#4-kafka-delivers-the-files)
5. [MinIO keeps the original and checked files](#5-minio-keeps-the-original-and-checked-files)
6. [Spark checks the data and calculates yield](#6-spark-checks-the-data-and-calculates-yield)
7. [PostgreSQL stores the results for the dashboard](#7-postgresql-stores-the-results-for-the-dashboard)

## 1. How the system works

**Did rice yield fall compared with the same season last year? How much rain was recorded during that season?** To answer both questions, we need harvest records and weather observations for the same place and dates.

This report follows a demonstration using **made-up data**. In the An Giang example, yield fell from 7 to 6 tonnes per hectare. Rainfall readings covered only 3 of 152 days. The example shows how to compare yields and spot gaps in the weather records. It cannot establish what happened in An Giang during the target period.

![Rice production records move through Kafka, MinIO and Spark to PostgreSQL and the dashboard. Airflow coordinates the work.](../assets/architecture-simple.png)

Read the diagram from left to right. It shows how rice records reach the dashboard. Daily weather records follow the same route. The three labels below describe how the information changes along the way.

| Stage | What we keep | Example |
|---|---|---|
| Bronze | Original files, exactly as received | A file listing daily rainfall readings |
| Silver | Records that passed the checks | Rainfall readings with valid dates and no duplicate days for the same province and boundaries |
| Gold | Results ready for reporting | Rice yield, recorded rainfall and the number of days with readings for each season |

## 2. From two files to a dashboard

The [sample files](../../src/tests/fixtures/rice_pipeline/approved/) contain **three harvest records and six daily weather observations**. One file tells us how much rice farmers grew and how much land they planted. The other tells us what weather was recorded on particular days.

```mermaid
sequenceDiagram
    participant A as Airflow
    participant K as Kafka
    participant W as Bronze worker
    participant M as MinIO
    participant S as Spark
    participant P as PostgreSQL
    participant D as Dashboard

    A->>K: Producer sends one message per file
    K-->>A: Confirm receipt of each message
    W->>K: Consumer asks for messages
    K-->>W: Return the files
    W->>M: Save originals and delivery records
    W->>K: Record progress after saving
    A->>M: Check that both files arrived
    M-->>A: Confirm both are available
    A->>S: Start the checks
    M-->>S: Provide the original files
    S->>M: Save checked records
    S-->>A: Report where the checked records are stored
    A->>S: Start seasonal calculations
    M-->>S: Provide the checked records
    S-->>A: Return results for each season
    A->>P: Publish the results together
    D->>P: Request the latest published results
    P-->>D: Return figures for display
```

Follow the **2024 An Giang harvest** through the diagram.

1. **Collect the records.** Airflow starts the work. Kafka delivers the two files to a program called the **Bronze worker**. The worker saves them in MinIO and records each delivery.
2. **Check both files.** Airflow waits until both files are available. Spark checks the harvest and weather records and saves the checked copies in MinIO.
3. **Match the dates.** The 2024 harvest season began on 1 November 2023 and ended on 31 March 2024. Spark includes rainfall from November because it belongs to that crop season, even though it fell in the previous calendar year.
4. **Publish the results.** Spark calculates yield and adds up the available rainfall readings. Airflow’s final task saves the results together in PostgreSQL, the database behind the dashboard.
5. **Read the dashboard.** When a reader opens the dashboard, it asks PostgreSQL for the latest published figures. The reader can see the results without running the calculations again.

## 3. Airflow coordinates the work

Airflow decides which step can start next. For example, if the harvest file arrives first, Airflow waits for confirmation that the weather file is also in storage before starting the checks.

### How does Airflow know when to start the next task?

The [Airflow workflow](../../src/airflow/dags/rice_medallion.py) defines which tasks depend on each other. Airflow calls this plan a **DAG**. Its scheduler checks which tasks have finished and starts the next eligible task. Here is what the four tasks pass along in the demonstration.

| Task | What it does | What the next step receives |
|---|---|---|
| Submit | Sends the harvest and weather files through Kafka | Two identifiers that tell Airflow which delivery receipts to look for |
| Bronze | Checks MinIO for both receipts | Directions to the original files and their descriptions |
| Silver | Starts Spark to check and save the records | Locations of the checked datasets and the number of accepted rows |
| Gold | Starts the seasonal calculations and publishes the results | A label, called a release ID, that identifies the published results |

Suppose the weather file arrives late. The [Bronze task](../../src/storage/receipts.py) checks for missing receipts every two seconds for up to three minutes. If it times out, Airflow waits 15 seconds and retries that task once. The successful Submit task stays complete, so the retry does not send both files again.

### Which workflows reach the dashboard?

Each row in the Airflow screen represents a **workflow**, a set of steps for a particular task. Four workflows belong to this report.

| Name on screen | What it does | Last step |
|---|---|---|
| `rice_demo` | Demonstrates the full process with sample records | Publish Gold results |
| `rice_approved` | Uses reviewed harvest and weather files when available | Publish Gold results |
| `rice_team` | Checks weather files downloaded by the team | Save Silver records |
| `rice_api` | Requests weather observations online for a place and date range | Save Bronze files |

![Airflow shows successful runs for the demonstration and the team weather import.](../assets/image_dag.png)

**Why can a successful run leave the dashboard unchanged?** The screenshot shows that both the demonstration and the team weather import succeeded. The team import finished when it saved the checked weather records. It had no harvests to combine with them, so it published no new yield figures. The fifth row, `rice_batch_warehouse`, is a separate practice example.

## 4. Kafka delivers the files

Kafka lets the program that sends files and the program that saves them work at different speeds. The sender can submit the next file while the worker is still saving the first one.

### Who sends and receives a Kafka message?

Follow `harvest.csv` through the demonstration.

| Role | What happens to the harvest file |
|---|---|
| [Producer](../../src/kafka/producer.py) · sender | Airflow’s Submit task calls the producer. It sends a message with the file contents, file name, size and a **checksum**, a value calculated from the contents to detect changes. |
| [Kafka broker](../../src/kafka/topics.py) · message server | Kafka stores the message in `team_raw`. Kafka calls a named stream of messages a **topic**. It returns the message’s position so the producer can identify the expected receipt. |
| [Consumer](../../src/kafka/consumer.py) · receiver | The Bronze worker requests one message at a time. It checks the file against its recorded size and checksum, then stores the original file and a receipt in MinIO. |

The worker records its progress in Kafka after it saves the outcome. Kafka divides a topic into sections called **partitions**. Each message has a numbered position, or **offset**, within its partition. The worker saves the next position to read so it can resume after a restart.

### What if delivery fails?

- **MinIO is unavailable.** The worker cannot save the outcome, so it leaves its position unchanged. It can read the message again after recovery.
- **The file has changed.** The worker saves the rejected message in quarantine and writes a receipt explaining the problem. It can then move on. Airflow reads the rejection and stops that batch before Spark processes it.

![Kafka shows four messages in the queue named team_raw.](../assets/image_kafka.png)

The screenshot shows four messages in `team_raw`. The demo sends the two small files inside two messages. For larger downloads, the [source selection code](../../src/ingestion/sources.py) sends the file location instead. A single message can therefore represent thousands of weather observations.

## 5. MinIO keeps the original and checked files

MinIO stores files in separate areas so the team can trace a result back to its source.

| Storage area | What goes there | When it helps |
|---|---|---|
| Bronze | Original files and delivery receipts | Check what arrived or repeat a calculation from the original records |
| Silver | Checked harvest and weather records, stored separately | Recalculate seasonal results without downloading the files again |
| Quarantine | Messages about missing, changed or invalid files | Investigate a problem before using the affected data |

### How can we trace a result back to the original file?

MinIO calls each storage area a **bucket** and each saved item an **object**. One delivery can create several objects with different purposes.

1. The Bronze worker saves an unchanged copy of `harvest.csv`. It uses the checksum to locate the copy, so a revised file with the same name can be stored separately.
2. It writes a **manifest**, a short description of the file, its source and its Kafka delivery. The receipt tells Airflow where to find that manifest.
3. When Spark finishes its checks, the Silver manifest connects the checked records to the original files. It also records where the next task can read the checked data.

When the team repeats a run, the [storage code](../../src/storage/objects.py) checks the manifest and compares the stored file’s size and checksum with the recorded values. This check catches a changed file before it can affect a calculation.

![The Bronze storage area in MinIO contains folders named raw and receipts.](../assets/image_bronze_sliver_minio.png)

In the screenshot, `raw` holds the original files and information about their sources. The `receipts` folder records what happened to each delivery. Together they contain 12 stored items, including the supporting records.

The team tested whether it could repeat the demonstration without access to the original downloads. Using the copies in Bronze, it recovered the same three harvests and the same total production of **17,000 tonnes**.

## 6. Spark checks the data and calculates yield

Spark does two jobs. It first checks the records, then uses them to calculate results for each crop season.

![Spark shows two completed jobs. RiceSilver took 21 seconds and RiceGold took 17 seconds.](../assets/image_spark.png)

### How does Spark prevent double counting?

The first job, [RiceSilver](../../src/spark/silver.py), took 21 seconds in the demonstration. Spark reads the files as tables. The [validation rules](../../src/quality/inputs.py) define what makes a row unique.

- **Harvest table.** Each province can have one row per year and crop season. Two harvests in different seasons of the same year are allowed.
- **Daily weather table.** Each province and version of its boundaries can have one row per date. Two rows for the same day would risk counting the same rainfall twice.

Spark stops the batch if it finds duplicates, negative rainfall or a season that ends before it begins. It saves the checked tables in MinIO using **Parquet**, a file format that lets Spark read selected columns when it needs them.

The separate team import checked **423,402 weather records**. It kept 4,680 monthly records apart from 418,722 daily records so a monthly total would never be added to the daily readings it covers.

### How do three weather readings become one seasonal result?

The second job, [RiceGold](../../src/spark/gold.py), took 17 seconds. Spark performs a **join**, which connects rows from two tables. It matches each harvest with weather readings for the same province and the same boundaries, from the first through the last day of the season. If there are no readings, Spark still keeps the harvest and marks the weather data as missing.

Spark then groups the matches by harvest. This step is called [aggregation](../../src/spark/seasonal.py). For An Giang, three daily readings belong to one harvest. Spark adds the rainfall readings together and counts the harvest only once.

| Question about the 2024 An Giang example | Calculation | Result |
|---|---|---|
| How much rice grew per hectare? | 6,000 tonnes ÷ 1,000 hectares | 6 tonnes per hectare |
| How much rain did the three readings record? | 4 mm + 5 mm + 2 mm | 11 mm |
| How many days had rainfall readings? | 3 days out of 152 | About 2% of the season |

**A missing reading is different from a recorded zero.** We know that the three readings add up to 11 mm. We do not know how much rain fell on the other 149 days. Spark keeps the harvest in the results and marks the weather record as incomplete.

## 7. PostgreSQL stores the results for the dashboard

PostgreSQL keeps the published results together in a central database called a **data warehouse**. The dashboard switches to the new results only after the database has saved the complete set. If saving fails, readers still see the previous figures.

### How does PostgreSQL keep a publication complete?

A **release** is one set of results ready to show together. The [publisher](../../src/postgres/publisher.py) saves production, weather and data quality records under the same release ID. It compares the number of harvests ready to publish with the count Spark accepted earlier.

For example, if Spark accepted three harvests but only two reached publication, the check would fail. PostgreSQL treats the writes and the change of the current release as one **transaction**. That means it can cancel all those changes together. Readers would still see the previous complete release.

### What happens when a reader opens the dashboard?

The browser asks the [dashboard server](../../src/main.py) for a particular set of figures. The server reads a **view**, a saved database query that selects the relevant information from the current release. It returns those figures to the browser, which displays them as tables.

| What the reader selects | What the server retrieves |
|---|---|
| Rice production | Harvested output, area and yield by province and season |
| Seasonal climate | Recorded rainfall, average temperature and humidity, and whether the observations cover the season |
| Data quality | How many crop seasons were expected, how many were recorded and what percentage is missing |

After publication, the system also [copies regional totals to Redis](../../src/etl/load/cache.py) for quick reuse. The dashboard reads PostgreSQL directly, so it can still show the published results if that temporary copy is unavailable.

![The dashboard labels the figures as synthetic and shows rice production by province and region.](../assets/image_gold_visualize.png)

The banner identifies the figures as sample data. The table below presents the three harvests in the demonstration. **Production** is the total weight of rice harvested. **Yield** is the weight harvested per hectare.

| Region | Harvest year | Production | Yield per hectare |
|---|---:|---:|---:|
| Mekong | 2023 | 7,000 tonnes | 7 tonnes |
| Mekong | 2024 | 6,000 tonnes | 6 tonnes |
| Red River | 2024 | 4,000 tonnes | 5 tonnes |

To compare years, look at the same province and season. In this example, both Mekong rows represent An Giang and the same crop season. The planted area stayed at 1,000 hectares, while production fell by 1,000 tonnes. That means **yield fell by 1 tonne per hectare**. The Red River example has only one year, so we cannot calculate a year-to-year change there.
