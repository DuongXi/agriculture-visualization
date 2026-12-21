# Data Warehousing: Concepts, Modeling, and Design

This guide reorganizes the material in [`docs/pdf/data-warehouse.md`](../pdf/data-warehouse.md) into a structured introduction. It covers why data warehouses exist, how they differ from operational databases, how dimensional models work, and how data is prepared for analysis.

## Contents

1. [Why integrate data?](#1-why-integrate-data)
2. [What is a data warehouse?](#2-what-is-a-data-warehouse)
3. [OLTP and OLAP](#3-oltp-and-olap)
4. [Data warehouse characteristics](#4-data-warehouse-characteristics)
5. [The ETL process and staging](#5-the-etl-process-and-staging)
6. [Metadata and lineage](#6-metadata-and-lineage)
7. [Dimensional modeling: facts, dimensions, and cubes](#7-dimensional-modeling-facts-dimensions-and-cubes)
8. [Dimension hierarchies and OLAP operations](#8-dimension-hierarchies-and-olap-operations)
9. [Warehouse schemas](#9-warehouse-schemas)
10. [Warehouse architecture and data marts](#10-warehouse-architecture-and-data-marts)
11. [Physical design and query performance](#11-physical-design-and-query-performance)
12. [Putting the ideas together](#12-putting-the-ideas-together)

---

## 1. Why Integrate Data?

Organizations often store information in separate systems: sales, finance, inventory, customer support, websites, and operational databases. Each system is designed for its own job and may use different hardware, formats, schemas, naming conventions, units, and business rules.

Combining these sources gives analysts and decision makers a more complete view. It can help an organization:

- Provide one place to find and reuse information.
- Combine data from systems that describe related parts of the business.
- Improve decisions and customer experience.
- Streamline operations and increase productivity.
- Compare performance and identify trends.
- Estimate future outcomes, such as demand or customer churn.

### Common integration challenges

- **Technical differences:** different hardware, database products, file formats, and deployment locations.
- **Structural differences:** different data models, schemas, and field names.
- **Meaning differences:** the same term may mean different things in different systems.
- **Quality differences:** missing, duplicated, inconsistent, or invalid values.
- **Organizational differences:** separate owners, access policies, privacy requirements, and business rules.

For example, one sales system may store prices before tax in US dollars, while another stores tax-inclusive prices in euros. Those values need consistent meaning and units before they can be compared correctly.

---

## 2. What Is a Data Warehouse?

A **data warehouse** is a system that brings data from multiple sources together and organizes it for reporting, analysis, and decision support.

It is not usually the system where day-to-day transactions are entered. Instead, data is copied from operational systems, cleaned and aligned, then made available in a form that is efficient for analytical questions.

```text
Operational sources -> integrate and prepare data -> data warehouse -> reports and analysis
```

The warehouse can support several kinds of work:

- **Information processing:** reports, tables, charts, dashboards, and basic statistics.
- **Analytical processing:** exploring measures across dimensions, including summaries and comparisons.
- **Data mining:** finding patterns and building models for classification or prediction.

Example questions include:

- Which customers and products generate the most revenue?
- Which regions have the highest or lowest margins?
- Which promotions have the greatest effect on sales?
- Which distribution channel performs best?
- Which customers are most likely to leave?
- How might a new product affect revenue?

### Benefits and trade-offs

- Analytical queries can run without slowing down transaction processing in the source systems.
- Data from multiple sources can be queried together.
- Historical data makes comparisons over time possible.
- Data can be cleaned and expressed consistently for business users.
- Warehouse data may not be as current as the source: it is often refreshed periodically rather than after every transaction.

---

## 3. OLTP and OLAP

**OLTP** means Online Transaction Processing. It describes systems that record and update everyday business activity.

**OLAP** means Online Analytical Processing. It describes systems and queries designed to explore and summarize large amounts of data.

| Topic | OLTP | OLAP |
|---|---|---|
| Main purpose | Run day-to-day operations | Analyze performance and trends |
| Typical work | Many short reads and writes | Fewer, larger analytical queries |
| Data | Detailed and current | Often historical and integrated |
| Query shape | Predictable; touches a few records | Complex; scans and aggregates many records |
| Updates | Frequent inserts, updates, and deletes | Loads happen periodically; analysis is mostly read-oriented |
| Modeling tendency | Normalized relational tables | Dimensional models, often denormalized |
| Example | Update an account balance | Compare monthly revenue by region and product |
| Main performance concern | Fast transactions, consistency, and concurrency | Query response time for large analyses |

### Why separate analytical work from transactions?

A report that calculates total sales across every order may read a large amount of data and consume substantial database resources. Running that work on the operational database can compete with customer-facing transactions. A warehouse provides a separate place to perform analysis, often over a consistent snapshot of prepared data.

---

## 4. Data Warehouse Characteristics

Four classic characteristics describe the purpose and behavior of a data warehouse.

### Subject-oriented

Data is organized around important business subjects, such as sales, customers, products, or inventory. The warehouse focuses on information useful for analysis rather than on the workflow of one operational application.

### Integrated

Data from different sources is aligned into consistent definitions and formats. Integration may standardize names, codes, units, currencies, and measures. For instance, product categories from two source systems may need to map to one shared category list.

### Time-variant

The warehouse keeps data across a longer time horizon so users can examine history and change. Operational systems often emphasize the current value; a warehouse may retain values across months or years. Time may be stored explicitly in a date dimension or represented by timestamps and effective dates.

### Non-volatile (analytical usage)

Warehouse data is generally loaded and then queried, rather than continuously edited by users as operational records are. Historical records are usually preserved so that analyses can explain what happened. In practice, warehouses do perform controlled updates, corrections, and reloads; “non-volatile” describes the analytical usage pattern, not a rule that data can never be changed.

---

## 5. The ETL Process and Staging

**ETL** stands for Extract, Transform, Load:

1. **Extract:** read data from source systems.
2. **Transform:** clean, validate, standardize, combine, and calculate values.
3. **Load:** write the prepared data into the warehouse.

```text
Source systems --extract--> staging --transform/validate--> warehouse --load--> data marts and BI
```

Some platforms use **ELT** instead: data is extracted and loaded first, then transformed inside the target platform. Both approaches aim to make data trustworthy and useful; the best choice depends on the tools, data volume, and processing requirements.

### Why ETL adds value

- Corrects or identifies errors in source data.
- Aligns fields from different systems so they can be used together.
- Applies documented business definitions and calculations.
- Records where data came from and how it changed.
- Structures data for reporting and business intelligence tools.

### Staging area

A **staging area** is temporary storage used while preparing source data. It is useful when sources cannot all be extracted at the same time, when several inputs need to be consolidated, or when data needs validation before it is published to the warehouse.

Staging can support:

- Consolidating extracts from multiple sources.
- Standardizing reference data and checking relationships.
- Detecting changes since the previous load.
- Cleaning and validating data.
- Reducing repeated load pressure on source systems.
- Scheduling source extracts independently.

A staging area is an implementation choice, not a mandatory component in every warehouse design.

---

## 6. Metadata and Lineage

**Metadata** is information that describes the warehouse and its data. A metadata repository may record:

- Schemas, tables, views, dimensions, hierarchies, and derived fields.
- Business terms, definitions, and data owners.
- How source fields map to warehouse fields.
- Transformation and aggregation rules.
- Data lineage: where data came from and how it was transformed.
- Load times, freshness, errors, audit records, and usage statistics.
- Whether data is active, archived, or removed.

Metadata helps users interpret data correctly and helps engineers investigate problems. For example, if a dashboard's revenue total changes unexpectedly, lineage can help identify the source and transformation that produced the value.

---

## 7. Dimensional Modeling: Facts, Dimensions, and Cubes

Dimensional modeling organizes analytical data around **facts** and **dimensions**.

### Facts and measures

A **fact** represents an event or observation that the business wants to analyze, such as a sale, shipment, or sensor reading. A fact table usually contains:

- Keys that refer to related dimensions.
- Numeric measures that can be analyzed, such as quantity, revenue, or cost.

Example sales measures include `units_sold`, `dollars_sold`, and `discount_amount`.

### Dimensions

A **dimension** describes the context of a fact. Common dimensions include:

- **Time:** day, week, month, quarter, year.
- **Product:** item, brand, category, product line.
- **Location:** office, city, country, region.
- **Customer:** customer, segment, account type.

Dimensions let users ask questions such as “sales by product, by month, by region.”

### Grain: state exactly what one fact row means

Before designing a fact table, define its **grain**: what one row represents. For example, one row might represent one product on one order line, or one sensor's measurement for one minute. Measures and keys should match that grain. A clear grain prevents accidental double-counting when tables are joined or aggregated.

### Multidimensional data and cubes

A **data cube** is a way to think about measures across several dimensions. A table has rows and columns, but a cube model can describe the same values across product, time, and location at once.

For example, sales volume can be analyzed by:

- Product: television, computer, car.
- Time: quarter, month, day.
- Location: country, region, city.

Each combination of dimension values forms a cell containing one or more measures. The cube is a conceptual model; a warehouse does not have to store data as a literal three-dimensional array.

### Cuboids and aggregation levels

Different combinations of dimensions create different summary views, often called **cuboids**. For product, date, and country, examples include:

- Sales by product, date, and country (detailed combination).
- Sales by product and date, across all countries.
- Sales by country only.
- Total sales across all products, dates, and countries.

The fully detailed view is the base cuboid. The total across all dimensions is the apex cuboid. The collection of possible summaries forms a lattice of cuboids.

---

## 8. Dimension Hierarchies and OLAP Operations

A **hierarchy** organizes values from detailed levels to broader levels. For example:

```text
Day -> Month -> Quarter -> Year
Office -> City -> Country -> Region -> All locations
Product item -> Product category -> Product group -> All products
```

Hierarchies let users summarize at different levels of detail. A price range can also be grouped into concepts such as inexpensive, moderate, and expensive.

Common OLAP operations include:

- **Roll up (drill up):** summarize to a higher level, such as city to country or month to year.
- **Drill down:** move from a summary to more detailed data, such as year to quarter to month.
- **Slice:** select one value in a dimension, such as sales for one year.
- **Dice:** select a range or set of values across multiple dimensions, such as two products in three regions over a quarter.
- **Pivot (rotate):** change the view by rearranging dimensions between rows, columns, or other axes.

These operations are ways to navigate analytical views. A report interface may call them by different names.

---

## 9. Warehouse Schemas

### Star schema

A **star schema** has a central fact table connected directly to dimension tables. The dimensions are often kept relatively wide and understandable for analysts.

```text
                 Time dimension
                       |
Product dimension -- Sales fact -- Location dimension
                       |
                Customer dimension
```

For example, a sales fact might contain `time_key`, `product_key`, `location_key`, `customer_key`, `units_sold`, and `dollars_sold`. The dimensions contain descriptive fields such as product name, country, customer segment, and calendar attributes.

### Snowflake schema

A **snowflake schema** is a variation of a star schema where some dimension data is normalized into related tables. For example, a product dimension may refer to separate category and supplier tables.

This can reduce repeated descriptive data, but it introduces more joins and can make the model less straightforward to query.

### Fact constellation (galaxy schema)

A **fact constellation** has multiple fact tables that share dimensions. For example, sales and shipping facts may both use time, product, and location dimensions. This supports analysis across several business processes while reusing consistent dimensions.

| Schema | Structure | Typical trade-off |
|---|---|---|
| Star | One fact table linked to denormalized dimensions | Simple to understand and query; descriptive values may repeat |
| Snowflake | Dimensions split into normalized related tables | Less repetition; more joins and complexity |
| Fact constellation | Multiple facts share dimensions | Models several processes consistently; requires careful design |

---

## 10. Warehouse Architecture and Data Marts

A common warehouse design uses tiers to separate responsibilities:

```text
Source systems
      |
      v
Integration / staging and data preparation
      |
      v
Enterprise data warehouse
      |
      v
Data marts, reports, OLAP, and data mining
```

The exact number and boundaries of tiers vary. A three-tier description commonly distinguishes data acquisition and storage, analytical processing, and user-facing tools.

### Enterprise data warehouse

An **enterprise data warehouse (EDW)** integrates information across the organization and supports shared business definitions across subjects and departments.

### Data mart

A **data mart** focuses on a department or business area, such as sales, finance, or human resources. It can be supplied from an enterprise warehouse, or in some architectures it can be integrated into a broader warehouse later.

### A practical design approach

1. Define a high-level model of the organization's important subjects and measures.
2. Build a shared warehouse foundation for integrated data.
3. Refine subject-area models and publish data marts for specific users.
4. Keep definitions consistent as new sources and business needs are added.

This avoids treating each data mart as an unrelated reporting database while still allowing teams to build focused analytical views.

---

## 11. Physical Design and Query Performance

Logical modeling describes what the data means. **Physical design** describes how it is stored and accessed efficiently.

Warehouse queries often scan and aggregate large amounts of data, so design choices may include:

- Precomputing and storing common summaries, called **materialization**.
- Choosing whether to materialize all, some, or none of the possible cube views.
- Indexing strategies, including bitmap indexes or join indexes where supported and appropriate.
- OLAP server approaches such as ROLAP, MOLAP, and HOLAP.
- Query planning and efficient aggregation.

Precomputed summaries can speed up common questions, but they require storage and must be refreshed when underlying data changes. The best choices depend on the workload and database platform.

The source material also highlights that warehouse models commonly favor simplicity and fewer joins for analytical use. This is a tendency rather than a universal rule: the model should fit the questions, data volume, and platform.

---

## 12. Putting the Ideas Together

Consider a retailer with separate order, customer, product, and shipping systems:

1. The systems produce operational data for OLTP workloads.
2. A scheduled pipeline extracts the data, perhaps using a staging area.
3. Transformations validate records and align definitions such as currency, product category, and time zone.
4. The warehouse stores business events in fact tables and descriptive context in dimensions.
5. Analysts roll up sales by month, drill down to day, slice by region, or pivot the report to compare products.
6. Data marts and BI tools provide focused views for sales, finance, or operations.
7. Metadata and lineage explain definitions, freshness, and the path from source to report.

The central idea is to keep operational processing effective while providing a consistent, historical, and understandable foundation for analysis.

---

## Glossary

| Term | Meaning |
|---|---|
| Data warehouse | Integrated data store designed for analysis and reporting |
| OLTP | Systems for recording and processing day-to-day transactions |
| OLAP | Analysis across large amounts of data, often using summaries and dimensions |
| ETL | Extract, transform, and load data into a target system |
| Staging area | Temporary place to consolidate and prepare extracted data |
| Fact | Business event or observation being analyzed |
| Measure | Numeric value in a fact, such as sales amount or quantity |
| Dimension | Descriptive context used to group and filter facts |
| Grain | What one row in a fact table represents |
| Data mart | Analytical data focused on one department or business area |
| Data lineage | Record of where data came from and how it was transformed |

## References

The source document lists foundational work and books, including:

- S. Chaudhuri and U. Dayal, “An Overview of Data Warehousing and OLAP Technology,” *ACM SIGMOD Record*, 1997.
- W. H. Inmon, *Building the Data Warehouse*, 1996.
- R. Kimball and M. Ross, *The Data Warehouse Toolkit: The Complete Guide to Dimensional Modeling*, 2nd edition, 2002.
- C. Imhoff, N. Galemmo, and J. G. Geiger, *Mastering Data Warehouse Design: Relational and Dimensional Techniques*, 2003.
- J. Gray et al., “Data Cube: A Relational Aggregation Operator Generalizing Group-By, Cross-Tab, and Sub-Totals,” 1997.
