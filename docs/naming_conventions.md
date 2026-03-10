# Naming Conventions

> This document defines the naming standards used throughout the AdventureWorks Data Warehouse project.
> All contributors should follow these conventions for consistency and maintainability.

---

## 1. Database Schemas

| Schema | Purpose | Example Objects |
|--------|---------|----------------|
| `bronze` | Raw copy of source data with metadata columns | `bronze.SalesOrderHeader` |
| `silver` | Cleansed, standardised, and enriched tables | `silver.sales_order_header` |
| `gold` | Star-schema consumption layer | `gold.fact_sales`, `gold.dim_customer` |

**Rules:**
- Schema names are **lowercase**, single word, no separators.
- Schemas are created automatically by pipeline scripts on first run.

---

## 2. Table Names

### Bronze Layer
- Retain the **exact source table name** (PascalCase) to preserve lineage traceability.
- Pattern: `bronze.<SourceTableName>`
- Examples: `bronze.SalesOrderHeader`, `bronze.Product`

### Silver Layer
- Use **snake_case** (all lowercase, underscores as separators).
- Name reflects the business entity, not the source table name.
- Pattern: `silver.<entity_name>`
- Examples: `silver.sales_order_header`, `silver.product`, `silver.date_dimension`

### Gold Layer
- Use **snake_case** with a mandatory prefix indicating the table type.

| Prefix | Table Type | Example |
|--------|------------|---------|
| `fact_` | Fact table | `gold.fact_sales` |
| `dim_` | Dimension table | `gold.dim_customer` |
| `bridge_` | Bridge / many-to-many | `gold.bridge_order_promo` |
| `agg_` | Pre-aggregated summary | `gold.agg_sales_monthly` |

---

## 3. Column Names

### General Rules
- All column names use **snake_case**.
- Names should be descriptive and unambiguous.
- Avoid abbreviations unless they are universally understood (e.g. `qty`, `id`, `sk`, `ts`).

### Key Columns

| Pattern | Meaning | Example |
|---------|---------|---------|
| `<entity>_sk` | Surrogate key (IDENTITY integer) | `customer_sk`, `product_sk` |
| `<entity>_id` | Natural / source key | `customer_id`, `product_id` |
| `<entity>_key` | Integer date key (YYYYMMDD) | `date_key`, `order_date_key` |

### Metadata Columns (Pipeline-injected)

| Column | Layer | Description |
|--------|-------|-------------|
| `_source_system` | Bronze | Name of the source system |
| `_load_timestamp` | Bronze | UTC timestamp when the row was loaded |
| `_batch_id` | Bronze | UUID identifying the load batch |
| `_silver_load_ts` | Silver, Gold | UTC timestamp of the Silver transform |

All pipeline metadata columns are **prefixed with `_`** to visually distinguish them from business columns.

### Measure Columns (Fact Tables)
- Numeric measures use descriptive nouns: `revenue`, `order_qty`, `unit_price`, `freight`.
- Computed/persisted columns are named with the formula implied: `gross_profit`, `is_active`.
- Boolean flags use the `is_` prefix: `is_online_order`, `is_weekend`, `is_active`.

### Date Columns
- Date columns are suffixed with `_date` for raw `DATE` types: `order_date`, `ship_date`.
- Integer date key columns are suffixed with `_key`: `order_date_key`, `ship_date_key`.

---

## 4. Constraint Names

| Constraint Type | Pattern | Example |
|----------------|---------|---------|
| Primary Key | `PK_<table>` | `PK_dim_customer` |
| Foreign Key | `FK_<fact>_<dim>` | `FK_fact_sales_customer` |
| Unique | `UQ_<table>_<column>` | `UQ_dim_customer_id` |
| Index (non-clustered) | `IX_<table>_<column>` | `IX_fact_sales_order_date` |
| Check | `CK_<table>_<rule>` | `CK_fact_sales_qty_positive` |
| Default | `DF_<table>_<column>` | `DF_fact_sales_discount` |

---

## 5. Python Files

| Pattern | Description | Example |
|---------|-------------|---------|
| `load_<layer>.py` | Data load/extract script | `load_bronze.py` |
| `transform_<layer>.py` | Transformation script | `transform_silver.py` |
| `test_<topic>.py` | pytest test module | `test_data_quality.py` |
| `utils_<topic>.py` | Shared utility module | `utils_db.py` |

- All Python files use **snake_case**.
- Function names use **snake_case**: `load_table()`, `transform_person()`.
- Constants use **UPPER_SNAKE_CASE**: `TARGET_SCHEMA`, `BATCH_ID`, `CONN_STR`.
- Class names use **PascalCase** (reserved for future use).

---

## 6. SQL Files

| Pattern | Description | Example |
|---------|-------------|---------|
| `ddl_<layer>.sql` | DDL to create schema/tables | `ddl_gold.sql` |
| `load_<layer>.sql` | DML to populate tables | `load_gold.sql` |
| `proc_<topic>.sql` | Stored procedures | `proc_refresh_gold.sql` |

- SQL keywords in **UPPERCASE**: `SELECT`, `FROM`, `WHERE`, `JOIN`.
- Object identifiers wrapped in square brackets: `[gold].[dim_customer]`.
- One statement per logical block; blocks separated by `GO`.

---

## 7. Folder / File Structure

```
adventureworks-data-warehouse/
├── datasets/          # Raw flat-file exports (if any); gitignored for large files
├── docs/              # Project documentation (Markdown)
├── scripts/
│   ├── bronze/        # Bronze layer extraction scripts
│   ├── silver/        # Silver layer transformation scripts
│   └── gold/          # Gold layer DDL + load scripts
├── tests/             # pytest data quality tests
├── powerbi/           # Power BI connection guide and DAX reference
├── README.md
├── requirements.txt
└── .gitignore
```

---

## 8. Git & GitHub Conventions

| Item | Convention |
|------|------------|
| Repository name | `kebab-case`: `adventureworks-data-warehouse` |
| Branch names | `kebab-case`: `feature/add-dim-employee`, `fix/null-order-date` |
| Commit messages | Imperative mood, 50 chars headline: `Add dim_date fiscal year columns` |
| Tags / releases | Semantic versioning: `v1.0.0`, `v1.1.0` |
