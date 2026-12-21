# Data Lakes: Concepts, Architecture, and Design

This guide reorganizes [`docs/pdf/data-lake.md`](../pdf/data-lake.md), which is a slide-style source, into a learning path. It moves from the problem a data lake addresses, through architecture and data organization, to implementation choices, benefits, and risks.

## Detailed contents tree

```text
Data Lakes: Concepts, Architecture, and Design
├── 1. Why data lakes emerged
│   ├── Traditional business analytics workflow
│   ├── Top-down data warehousing and bottom-up data lakes
│   └── The changing assumptions about data and value
├── 2. What a data lake is
│   ├── Definition and purpose
│   ├── Structured, semi-structured, and unstructured data
│   └── Native and near-native formats
├── 3. Data warehouse and data lake compared
│   ├── Schema-on-write and schema-on-read
│   ├── Data quality, users, and analytics
│   ├── Cost, performance, and freshness
│   └── Why the two are complementary
├── 4. Data lake lifecycle and architecture
│   ├── Sources and ingestion
│   ├── Storage and organization
│   ├── Transformation and refinement
│   ├── Query and analytics engines
│   └── Consumption and action
├── 5. Core platform components
│   ├── Data storage
│   ├── Ingestion and orchestration
│   ├── Metadata catalog and master data
│   ├── Governance and security
│   ├── Processing and analytics engines
│   └── BI, machine learning, and applications
├── 6. Organizing data into zones
│   ├── Staging / landing
│   ├── Raw
│   ├── Standardized
│   ├── Cleansed
│   ├── Curated / application
│   └── Sandbox
├── 7. Example folder and file design
│   ├── Project and time-based partition paths
│   ├── Raw file conventions
│   ├── Queryable columnar formats
│   └── Compression and small-file handling
├── 8. Common workloads and deployment patterns
│   ├── Batch and interactive queries
│   ├── Streaming and real-time analytics
│   ├── Machine learning and data discovery
│   └── Cloud and distributed storage examples
├── 9. Data lakehouse
│   ├── Why a lakehouse approach emerged
│   └── Transactions, versions, audit, and schema evolution
├── 10. Benefits, challenges, and risks
│   ├── Benefits
│   ├── Operational and governance challenges
│   └── The data swamp risk and how to avoid it
├── 11. Design checklist
└── 12. End-to-end example
```

## Why the contents are organized this way

The source slides introduce the traditional analytics process, then contrast warehouse and lake approaches, and later jump between cloud products, lake zones, file formats, benefits, risks, and lakehouse ideas. That order works during a lecture with diagrams, but is harder to follow as a written reference.

This guide uses a dependency-based order:

1. Explain the problem before introducing the solution.
2. Define a data lake before comparing it with a warehouse.
3. Show the end-to-end flow before naming platform components.
4. Explain zones and file layouts after readers understand the lifecycle.
5. Cover products and workloads as examples of implementation choices, not as the definition of a data lake.
6. Finish with trade-offs and a practical checklist so readers can judge when the design fits.

This keeps the conceptual model separate from vendor-specific examples and makes the table of contents useful as a study path.

---

## 1. Why Data Lakes Emerged

### Traditional business analytics workflow

A traditional warehouse project often starts with questions from business users. The team identifies reports, selects the required sources, designs a target schema, builds an Extract-Transform-Load (ETL) pipeline, and then publishes reports.

```text
Business questions
  -> identify required sources
  -> design target schema and queries
  -> extract, transform, and load selected data
  -> publish reports and analysis
```

This is a useful approach when requirements and data formats are understood. It can become slow to change when new sources, formats, or questions appear. Data that was not selected for the original requirements may be discarded or archived, so a new question can require new integration work.

### Top-down and bottom-up approaches

Data warehousing commonly follows a **top-down** approach: begin with business strategy and questions, define the needed model, and prepare the data for known analytics.

A data lake commonly follows a more **bottom-up** approach: collect data from many sources, retain it in relatively native form, and let analysis and use cases develop over time.

These are broad tendencies, not strict rules. A warehouse can ingest new data iteratively, and a lake still needs purpose, governance, and ownership.

### Changing assumptions about data value

The data lake idea emphasizes that data not useful for today's reports may become useful for later analysis, machine learning, or investigation. Retaining more source data can preserve future options, but indiscriminate retention creates costs, privacy risks, and confusion. Data should be retained according to access, governance, legal, and business requirements.

---

## 2. What Is a Data Lake?

A **data lake** is a centralized repository designed to store data from many sources and in many formats, often at large scale. It typically preserves data in its original or near-original form so different tools and users can prepare it for different purposes.

It may hold:

- **Structured data:** rows and columns from relational databases or business systems.
- **Semi-structured data:** JSON, XML, event records, and application logs.
- **Unstructured data:** images, audio, video, documents, and other files.
- **Streaming data:** events arriving continuously from devices or applications.

The lake often stores a less-refined view than a traditional warehouse. Users or processing jobs apply structure and transformations as the data is read or prepared for a specific use. This is called **schema-on-read**.

The data lake is not merely a large folder or a particular storage product. It is a managed data environment that also needs metadata, security, governance, processing, and ways for people and applications to use the data.

---

## 3. Data Warehouse and Data Lake Compared

| Characteristic | Data warehouse | Data lake |
|---|---|---|
| Common inputs | Mostly relational and operational business data | Relational, non-relational, logs, devices, web, mobile, social, and files |
| When schema is applied | Before or while data is loaded (**schema-on-write**) | Often when data is read or prepared for use (**schema-on-read**) |
| Typical stored data | Curated and modeled for consistent reporting | Raw through curated data, including data not yet assigned a use |
| Common users | Business analysts and reporting teams | Data engineers, developers, data scientists, and analysts |
| Common uses | BI, reports, dashboards, structured analysis | Discovery, machine learning, profiling, streaming, and diverse analytics |
| Query experience | Often optimized for consistent, fast analytical queries | Depends on format, engine, layout, and workload; may need preparation |
| Cost and flexibility | Often higher-cost storage and more deliberate modeling | Can use scalable, lower-cost storage and retain varied formats |

### Schema-on-write

In a warehouse-oriented flow, the team defines how the data should be structured before or during loading. Invalid or unexpected data may need to be transformed or rejected before it enters the modeled tables.

### Schema-on-read

In a lake-oriented flow, source data can be stored first, and a schema or interpretation is applied when a user or job reads it. This allows the same source data to support different use cases, but users need reliable metadata and clear rules to interpret it correctly.

### They work well together

A data lake and a warehouse are often complementary. The lake can retain source data and support exploration or advanced processing. Trusted, curated datasets can then be loaded into a warehouse or data mart for consistent BI and reporting.

```text
Many sources -> data lake -> refine useful data -> warehouse / data marts -> BI
                       \-> exploration, streaming, machine learning
```

---

## 4. Data Lake Lifecycle and Architecture

A useful way to understand a lake is as a flow from source to use:

```text
Sources -> ingest -> store -> catalog and govern -> process/refine -> analyze -> consume or act
```

### Sources

Sources may include OLTP databases, ERP and CRM systems, line-of-business applications, websites, clickstreams, social platforms, sensors, devices, and files such as video.

### Ingestion

Data may arrive in batches or continuously as events. Ingestion should record what arrived, when it arrived, and whether the transfer succeeded. Some data is copied in full; other pipelines capture only changes.

### Storage

The lake stores data in files or objects, often on distributed or cloud storage. Raw copies may be retained separately from transformed outputs so they can be reprocessed when business rules change.

### Refinement and processing

Processing jobs may standardize, validate, deduplicate, join, aggregate, or enrich data. The output can be a curated dataset, a warehouse load, or a model input.

### Query and consumption

Users and applications consume data through batch queries, interactive engines, BI tools, notebooks, machine-learning systems, APIs, or operational applications.

### Monitoring and telemetry

The platform should monitor ingestion delay, data freshness, job failures, resource use, access, and data quality. Monitoring is part of the architecture, not an optional afterthought: without it, missing or stale data may go unnoticed.

---

## 5. Core Platform Components

A complete data lake environment commonly includes:

| Component | Role |
|---|---|
| Data storage | Holds raw, intermediate, and curated data |
| Ingestion tools | Move batch files, database changes, and streaming events into storage |
| Orchestration | Schedules jobs, manages dependencies, retries failures, and tracks runs |
| Metadata catalog | Helps users find datasets and understand schemas and ownership |
| Master/reference data | Provides shared identifiers and definitions, such as product or location codes |
| Governance | Defines ownership, classification, retention, quality, and permitted use |
| Security | Controls identity, access, encryption, and auditing |
| Processing engines | Transform, query, and analyze data, often across distributed machines |
| BI and analytics | Present reports, dashboards, exploration, and machine-learning outputs |

Cloud reference architectures may map these roles to vendor services for object storage, event ingestion, orchestration, cataloging, SQL warehouses, stream processing, and machine learning. The product names change over time; the responsibilities are the more durable design concepts.

---

## 6. Organizing Data into Zones

Zones describe the level of processing and intended use of data. Names differ between organizations, and not every lake needs every zone.

```text
Landing / Staging -> Raw -> Standardized -> Cleansed -> Curated / Application
                                      \-----------------> Sandbox
```

### Landing or staging

Temporary area for data as it is received or moved. It may be cleared after a successful load, depending on recovery and audit needs.

### Raw

Preserves source data with little or no transformation. Keeping an original copy supports reprocessing and investigation. Record source, arrival time, and ingestion status.

### Standardized

Applies common technical conventions, such as consistent encodings, timestamps, time zones, field names, or file layout, while keeping the data close to its source meaning.

### Cleansed

Applies data-quality rules: validate required fields, address duplicates, correct recognized errors, and identify records that need review. Keep enough lineage to understand what changed.

### Curated or application

Transforms data for a defined business use. It may apply business rules, joins, aggregations, or dimensional models and can feed a warehouse, data mart, dashboard, or application.

### Sandbox

An area where analysts and data scientists can explore and transform data. Access should still follow privacy and security rules; “sandbox” does not mean uncontrolled or untracked.

---

## 7. Example Folder and File Design

An example path can group data by project and arrival time:

```text
lake/
  raw-files/<project>/year=<YYYY>/month=<MM>/day=<DD>/hour=<HH>/minute=<MM>/...
  raw-data/<project>/year=<YYYY>/month=<MM>/day=<DD>/...
  business-data/<project>/year=<YYYY>/month=<MM>/...
```

The source slides suggest that data becomes more processed as it moves from raw files to raw/queryable data and business data. Their approximate daily sizes (TBs, GBs, and MBs) are examples from the slides, not general sizing rules. Actual volumes depend on the source and workload.

### File format choices

| Zone / purpose | Example format | Reasoning |
|---|---|---|
| Raw landing | Preserve the source format where practical | Keeps ingestion simple and retains source representation |
| Intermediate processing | A splittable or efficient format, depending on tools | Can support parallel processing and combining small files |
| Curated analytical data | Columnar formats such as Parquet | Reads selected columns efficiently and often compresses well |

Compression options such as Gzip and Snappy make different trade-offs between compression ratio and processing speed. The best format depends on the engines and consumers. For example, a format supported by the query engine and downstream warehouse is more useful than one chosen in isolation.

### Avoiding the small-file problem

Very many tiny files can make distributed queries slower because systems spend time listing and opening files. Pipelines may compact small files into larger ones, while preserving partitioning that helps common queries. File sizes and partition keys should be chosen from measured workloads rather than copied from a generic example.

---

## 8. Common Workloads and Deployment Patterns

Data lakes can support several workloads:

- **Batch queries:** analyze data collected over a period.
- **Interactive queries:** explore a dataset and adjust questions quickly.
- **Streaming analytics:** process events as they arrive.
- **Machine learning:** build features, train models, and evaluate predictions.
- **Data discovery and profiling:** investigate unfamiliar datasets and patterns.
- **BI:** consume curated data in dashboards and reports.

Cloud and on-premises architectures may use distributed storage and processing frameworks. The source slides include Azure examples (Data Lake Store, HDInsight, Data Lake Analytics, Event Hubs, and related services), as well as AWS storage and third-party lake platforms. Treat these as historical examples of architectural roles; verify current product names and availability before using them in a new design.

The important architecture question is which capabilities are needed: storage, ingestion, catalog, governance, query, streaming, orchestration, and machine learning. A lake does not require one specific vendor stack.

---

## 9. Data Lakehouse

A **data lakehouse** is an approach that combines flexible lake storage with capabilities commonly associated with warehouses. The source slides call out features such as:

- Audit history.
- Data versioning.
- Distributed storage and computing.
- ACID transactions (reliable grouped changes).
- Dynamic schema evolution (controlled changes to data structure).

These features can make data stored in a lake more reliable for shared analytical workloads. “Lakehouse” describes an architectural approach; available guarantees and behavior depend on the specific storage format and platform.

---

## 10. Benefits, Challenges, and Risks

### Benefits

- Retains varied data, including data not yet used in reports.
- Supports discovery and advanced analytics, including machine learning.
- Scales storage and processing as data grows.
- Can reduce storage cost for large volumes when designed and operated well.
- Lets teams refine data for several uses without forcing every source into one schema at ingestion time.

### Challenges

- **Silos:** data may remain split across teams and sources unless ownership and access are addressed.
- **Co-location:** bringing data together can be difficult and expensive, especially across networks or regions.
- **Performance and scale:** storage growth does not automatically make queries fast; file layout, formats, engines, and workload management matter.
- **Security and compliance:** broad data collection can increase privacy, residency, retention, and access-control obligations.
- **Tool variety:** different teams may use incompatible processing and analytics tools.
- **Operations:** pipelines, catalogs, quality checks, and monitoring need ongoing ownership.

### Data swamp risk

A lake can lose trust and usefulness when it contains files with no clear owner, description, quality status, or access policy. Users cannot tell which dataset is current or safe to use. This unmanaged state is often called a **data swamp**.

Reduce this risk by requiring, at minimum:

- A named owner and business purpose for each important dataset.
- Catalog entries with descriptions, schema, source, and freshness.
- Access controls and data classification.
- Quality and completeness checks appropriate to the use.
- Retention and deletion rules.
- Lineage from source through transformations to consumers.

---

## 11. Design Checklist

Before building or extending a lake, ask:

- Which business problems and users will it support?
- Which data sources, formats, and arrival patterns are in scope?
- What should be preserved in raw form, and for how long?
- What zones and quality checks are needed?
- Who owns each dataset, and how will users find it?
- How will identity, access, encryption, privacy, and audit be managed?
- Which batch, streaming, BI, and machine-learning workloads are required?
- Which formats, partitions, and compaction strategy fit measured queries?
- How will freshness, failures, costs, and usage be monitored?
- Which curated outputs should feed a warehouse or data mart?

---

## 12. End-to-End Example

Suppose a retailer wants to combine sales transactions, website clickstream events, inventory records, and product images.

1. Batch extracts and streaming events arrive in the landing area.
2. The raw zone preserves source records and files with source and arrival metadata.
3. Standardization aligns timestamps, encodings, and product identifiers.
4. Quality checks identify duplicate orders, unknown products, and malformed events.
5. Curated sales and inventory datasets apply business definitions and are stored in query-friendly formats.
6. A warehouse receives trusted sales facts and shared product, customer, and time dimensions for regular BI.
7. Data scientists use clickstream and image data for discovery and prediction, subject to access policy.
8. Monitoring reports ingestion freshness, failed jobs, data-quality results, and query cost.

The lake preserves flexible source data and supports different processing needs. The warehouse provides a consistent, modeled dataset for repeatable reporting. Governance, metadata, and monitoring make both layers understandable and dependable.

## Source notes

The source PDF is a slide deck and includes overview diagrams and product-specific reference architectures. This guide preserves its core concepts while grouping the material by learning sequence. Vendor product names and numerical sizing examples in the slides should be treated as source-era examples, not current recommendations.
