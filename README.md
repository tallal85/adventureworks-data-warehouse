# AdventureWorks Data Warehouse

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white)
![SQL Server](https://img.shields.io/badge/SQL%20Server-2019%2B-CC2927?style=flat-square&logo=microsoftsqlserver&logoColor=white)
![Power BI](https://img.shields.io/badge/Power%20BI-Report-F2C811?style=flat-square&logo=powerbi&logoColor=black)
![License](https://img.shields.io/badge/License-MIT-green?style=flat-square)
![Architecture](https://img.shields.io/badge/Architecture-Medallion-blueviolet?style=flat-square)

A portfolio-grade **Data Engineering** project that implements a full end-to-end **Medallion Architecture** (Bronze → Silver → Gold) on Microsoft SQL Server, using Python + pandas + SQLAlchemy to transform the AdventureWorks OLTP database into a star-schema data warehouse ready for Power BI reporting.

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────────────────┐
│                     MEDALLION ARCHITECTURE                              │
│                                                                         │
│  ┌─────────────┐    ┌─────────────┐    ┌─────────────────────────────┐ │
│  │   SOURCE    │    │   BRONZE    │    │           SILVER            │ │
│  │             │    │             │    │                             │ │
│  │AdventureWorks│──▶│ Raw copy of │──▶│ Cleansed · Standardised    │ │
│  │    OLTP     │    │ 9 source    │    │ Typed · Deduplicated        │ │
│  │  SQL Server │    │ tables +    │    │ Enriched · snake_case cols  │ │
│  │             │    │ metadata    │    │ + Date Dimension generated  │ │
│  └─────────────┘    │ columns     │    └──────────────┬──────────────┘ │
│                     └─────────────┘                   │                │
│                                                        ▼                │
│                                        ┌─────────────────────────────┐ │
│                                        │            GOLD             │ │
│                                        │                             │ │
│                                        │       STAR SCHEMA           │ │
│                                        │  fact_sales                 │ │
│                                        │  dim_customer               │ │
│                                        │  dim_product                │ │
│                                        │  dim_date                   │ │
│                                        │  dim_territory              │ │
│                                        │                             │ │
│                                        │  Surrogate keys · FKs       │ │
│                                        │  Indexes · Computed cols    │ │
│                                        └──────────────┬──────────────┘ │
└───────────────────────────────────────────────────────│─────────────────┘
                                                        │
                                                        ▼
                                              ┌──────────────────┐
                                              │   Power BI       │
                                              │   Dashboards     │
                                              └──────────────────┘
```

---

## Star Schema

```
                         ┌──────────────┐
                         │  dim_date    │
                         │──────────────│
                         │ date_key  PK │
                         │ full_date    │
                         │ year         │
                         │ quarter      │
                         │ month        │
                         │ fiscal_year  │
                         │ is_weekend   │
                         └──────┬───────┘
                                │
          ┌─────────────────────┼──────────────────────┐
          │                     │                      │
   ┌──────┴──────┐    ┌─────────┴──────────┐   ┌──────┴────────┐
   │dim_customer │    │    fact_sales       │   │ dim_product   │
   │─────────────│    │────────────────────│   │───────────────│
   │customer_sk PK│◀──│customer_sk      FK │──▶│ product_sk PK │
   │customer_id  │    │product_sk       FK │   │ product_id    │
   │full_name    │    │territory_sk     FK │   │ product_name  │
   │city         │    │order_date_key   FK │   │ subcategory   │
   │country_code │    │ship_date_key    FK │   │ list_price    │
   │territory_id │    │──────────────────── │   │ standard_cost │
   └─────────────┘    │order_qty           │   │ is_active     │
                      │unit_price          │   └───────────────┘
                      │revenue             │
                      │gross_profit        │   ┌───────────────┐
                      │line_total          │   │dim_territory  │
                      │freight             │◀──│───────────────│
                      │tax_amount          │   │territory_sk PK│
                      └────────────────────┘   │territory_name │
                                               │country_code   │
                                               │territory_group│
                                               └───────────────┘
```

---

## Project Structure

```
adventureworks-data-warehouse/
├── datasets/                      # Raw flat-file exports (gitignored)
├── docs/
│   ├── data_catalog.md            # Field-by-field Gold layer documentation
│   └── naming_conventions.md      # Naming standards for all project artefacts
├── scripts/
│   ├── bronze/
│   │   └── load_bronze.py         # Extract 9 AW tables → Bronze (full refresh)
│   ├── silver/
│   │   └── transform_silver.py    # Cleanse, standardise, enrich → Silver
│   └── gold/
│       ├── ddl_gold.sql           # T-SQL: create star schema tables + indexes
│       └── load_gold.sql          # T-SQL: populate Gold from Silver
├── tests/
│   └── test_data_quality.py       # 20 automated pytest data quality checks
├── powerbi/
│   └── README.md                  # Power BI connection guide + DAX measures
├── README.md
├── requirements.txt
└── .gitignore
```

---

## Data Sources

The following 9 tables are extracted from the **AdventureWorks2022** OLTP database:

| Source Schema | Table | Bronze Table | Description |
|--------------|-------|-------------|-------------|
| `Sales` | `SalesOrderHeader` | `bronze.SalesOrderHeader` | Order-level sales data |
| `Sales` | `SalesOrderDetail` | `bronze.SalesOrderDetail` | Line-item sales data |
| `Sales` | `SalesTerritory` | `bronze.SalesTerritory` | Sales region reference |
| `Sales` | `Customer` | `bronze.Customer` | Customer reference |
| `Person` | `Person` | `bronze.Person` | Person/contact details |
| `Person` | `Address` | `bronze.Address` | Address reference |
| `Person` | `StateProvince` | `bronze.StateProvince` | State/province lookup |
| `Production` | `Product` | `bronze.Product` | Product catalogue |
| `Production` | `ProductSubcategory` | `bronze.ProductSubcategory` | Product categories |

---

## Gold Layer Data Catalog (Summary)

| Table | Grain | Key Columns | Rows (approx.) |
|-------|-------|-------------|----------------|
| `gold.dim_date` | One row per calendar day | `date_key` (YYYYMMDD) | ~3,000 |
| `gold.dim_territory` | One row per sales territory | `territory_sk`, `territory_id` | ~10 |
| `gold.dim_customer` | One row per customer | `customer_sk`, `customer_id` | ~19,000 |
| `gold.dim_product` | One row per product | `product_sk`, `product_id` | ~500 |
| `gold.fact_sales` | One row per order line item | `sales_fact_sk`, `sales_order_detail_id` | ~120,000 |

For full field-level documentation, see [`docs/data_catalog.md`](docs/data_catalog.md).

---

## Prerequisites

| Requirement | Version | Notes |
|-------------|---------|-------|
| Python | 3.11+ | |
| SQL Server | 2019+ | Express edition works |
| ODBC Driver | 17 or 18 for SQL Server | [Download](https://learn.microsoft.com/en-us/sql/connect/odbc/download-odbc-driver-for-sql-server) |
| AdventureWorks2022 | — | [Download .bak](https://github.com/Microsoft/sql-server-samples/releases/tag/adventureworks) |
| Power BI Desktop | Latest | Optional — for reports |

---

## Setup & Usage

### 1. Clone the repository

```bash
git clone https://github.com/<your-username>/adventureworks-data-warehouse.git
cd adventureworks-data-warehouse
```

### 2. Create a virtual environment and install dependencies

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 3. Restore AdventureWorks to SQL Server

```sql
RESTORE DATABASE [AdventureWorks2022]
FROM DISK = '/path/to/AdventureWorks2022.bak'
WITH MOVE 'AdventureWorks2022'     TO '/var/opt/mssql/data/AdventureWorks2022.mdf',
     MOVE 'AdventureWorks2022_log' TO '/var/opt/mssql/data/AdventureWorks2022_log.ldf';
```

### 4. Create the DataWarehouse database

```sql
CREATE DATABASE [DataWarehouse];
```

### 5. Update connection strings

Edit the `SOURCE_CONN` / `TARGET_CONN` / `CONN_STR` variables at the top of each script to match your SQL Server instance. Alternatively, set the `DW_CONN_STR` environment variable for the tests.

### 6. Run the Bronze load

```bash
python scripts/bronze/load_bronze.py
```

### 7. Run the Silver transform

```bash
python scripts/silver/transform_silver.py
```

### 8. Create the Gold schema and load it

```bash
# Run DDL once (creates tables, indexes, FK constraints)
sqlcmd -S localhost -d DataWarehouse -i scripts/gold/ddl_gold.sql

# Load data from Silver into Gold
sqlcmd -S localhost -d DataWarehouse -i scripts/gold/load_gold.sql
```

### 9. Run data quality tests

```bash
pytest tests/test_data_quality.py -v
```

### 10. Connect Power BI

See [`powerbi/README.md`](powerbi/README.md) for the full connection guide and DAX measures library.

---

## Pipeline Execution Order

```
load_bronze.py  →  transform_silver.py  →  ddl_gold.sql  →  load_gold.sql  →  pytest
```

---

## Key Design Decisions

| Decision | Rationale |
|----------|-----------|
| **Full refresh** at each layer | Simplest correctness guarantee for a portfolio project; easy to extend to incremental with `ModifiedDate` watermarks |
| **Integer date key** (`YYYYMMDD`) | Eliminates join overhead vs string keys; readable in SQL queries |
| **Computed columns** in Gold | `gross_profit` and `is_active` are derived on-the-fly, ensuring consistency without duplication |
| **Surrogate keys** via `IDENTITY` | Standard DW practice; decouples warehouse from source key changes |
| **Metadata `_` prefix columns** | Visually separates pipeline bookkeeping from business columns |
| **pytest for data quality** | Automated, version-controlled checks that can be run in CI/CD |

---

## License

This project is released under the [MIT License](LICENSE).

AdventureWorks sample data is copyright Microsoft Corporation and is provided under the [Microsoft Public License (Ms-PL)](https://github.com/Microsoft/sql-server-samples/blob/master/license.txt).
