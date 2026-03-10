# Data Catalog — Gold Layer

> **Database:** `DataWarehouse`  **Schema:** `gold`
> Last updated: 2025-01-01

This catalog documents every table and column in the Gold (consumption) layer of the AdventureWorks Data Warehouse. The Gold layer implements a classic **star schema** optimised for Power BI and ad-hoc SQL reporting.

---

## Table of Contents
1. [dim_date](#1-dim_date)
2. [dim_territory](#2-dim_territory)
3. [dim_customer](#3-dim_customer)
4. [dim_product](#4-dim_product)
5. [fact_sales](#5-fact_sales)
6. [Lineage Overview](#6-lineage-overview)

---

## 1. `dim_date`

**Description:** Calendar and fiscal-year date dimension spanning all order history plus ±1 year buffer. The natural key (`date_key`) is used instead of a surrogate to allow direct integer joins from fact tables.

| Column | Data Type | Nullable | Description |
|--------|-----------|----------|-------------|
| `date_key` | `INT` | NO | **PK.** Integer date in `YYYYMMDD` format (e.g. `20140101`) |
| `full_date` | `DATE` | NO | The calendar date |
| `year` | `SMALLINT` | NO | Calendar year (e.g. `2014`) |
| `quarter` | `TINYINT` | NO | Calendar quarter (1–4) |
| `month` | `TINYINT` | NO | Calendar month (1–12) |
| `month_name` | `NVARCHAR(10)` | NO | Full month name (e.g. `January`) |
| `month_short` | `NVARCHAR(3)` | NO | Abbreviated month (e.g. `Jan`) |
| `week_of_year` | `TINYINT` | NO | ISO week number (1–53) |
| `day_of_year` | `SMALLINT` | NO | Day within the year (1–366) |
| `day_of_month` | `TINYINT` | NO | Day within the month (1–31) |
| `day_of_week` | `TINYINT` | NO | Day of week: `1` = Monday … `7` = Sunday |
| `day_name` | `NVARCHAR(10)` | NO | Full day name (e.g. `Monday`) |
| `day_short` | `NVARCHAR(3)` | NO | Abbreviated day (e.g. `Mon`) |
| `is_weekend` | `BIT` | NO | `1` if Saturday or Sunday |
| `is_weekday` | `BIT` | NO | `1` if Monday–Friday |
| `year_month` | `NCHAR(7)` | NO | ISO year-month string `YYYY-MM` |
| `year_quarter` | `NVARCHAR(8)` | NO | Year + quarter label (e.g. `2014-Q1`) |
| `fiscal_year` | `SMALLINT` | NO | Fiscal year starting 1 July |
| `fiscal_quarter` | `TINYINT` | NO | Fiscal quarter (1–4, relative to July) |
| `fiscal_year_label` | `NVARCHAR(8)` | NO | Fiscal year label (e.g. `FY2014`) |

**Source:** Generated programmatically in `scripts/silver/transform_silver.py` from the min/max order date range in `bronze.SalesOrderHeader`.

---

## 2. `dim_territory`

**Description:** Sales territory reference data aligned with AdventureWorks' regional hierarchy.

| Column | Data Type | Nullable | Description |
|--------|-----------|----------|-------------|
| `territory_sk` | `INT` | NO | **PK.** Surrogate key (IDENTITY) |
| `territory_id` | `INT` | NO | Natural key from `Sales.SalesTerritory` |
| `territory_name` | `NVARCHAR(50)` | NO | Territory name (e.g. `Northwest`) |
| `country_region_code` | `NVARCHAR(3)` | NO | ISO country code (e.g. `US`, `CA`, `AU`) |
| `territory_group` | `NVARCHAR(50)` | NO | High-level region group (e.g. `North America`) |
| `_silver_load_ts` | `DATETIME2` | YES | Timestamp of the Silver transform run |

**Source:** `silver.sales_territory` ← `bronze.SalesTerritory` ← `Sales.SalesTerritory`

---

## 3. `dim_customer`

**Description:** Conformed customer dimension combining customer, person, address, and geography data into a single denormalised row per customer.

| Column | Data Type | Nullable | Description |
|--------|-----------|----------|-------------|
| `customer_sk` | `INT` | NO | **PK.** Surrogate key (IDENTITY) |
| `customer_id` | `INT` | NO | Natural key from `Sales.Customer` |
| `account_number` | `NVARCHAR(20)` | YES | Customer account number |
| `first_name` | `NVARCHAR(50)` | YES | Customer first name |
| `middle_name` | `NVARCHAR(50)` | YES | Customer middle name |
| `last_name` | `NVARCHAR(50)` | YES | Customer last name |
| `full_name` | `NVARCHAR(150)` | YES | Concatenated full name (derived in Silver) |
| `person_type` | `NCHAR(2)` | YES | Person type code (e.g. `IN` = Individual) |
| `email_promotion` | `TINYINT` | YES | Email marketing preference (0/1/2) |
| `city` | `NVARCHAR(30)` | YES | Customer city |
| `state_province_name` | `NVARCHAR(50)` | YES | Full state/province name |
| `state_province_code` | `NVARCHAR(3)` | YES | State/province code |
| `country_region_code` | `NVARCHAR(3)` | YES | ISO country code |
| `postal_code` | `NVARCHAR(15)` | YES | Postal/ZIP code |
| `territory_id` | `INT` | YES | FK → `dim_territory.territory_id` (natural key reference) |
| `_silver_load_ts` | `DATETIME2` | YES | Timestamp of the Silver transform run |

**Source:** `silver.customer` JOIN `silver.person` JOIN `silver.address` JOIN `silver.state_province`

---

## 4. `dim_product`

**Description:** Product dimension with subcategory name denormalised for simplified reporting without additional joins.

| Column | Data Type | Nullable | Description |
|--------|-----------|----------|-------------|
| `product_sk` | `INT` | NO | **PK.** Surrogate key (IDENTITY) |
| `product_id` | `INT` | NO | Natural key from `Production.Product` |
| `product_name` | `NVARCHAR(50)` | NO | Product name |
| `product_number` | `NVARCHAR(25)` | YES | Product SKU / number |
| `color` | `NVARCHAR(15)` | YES | Colour (defaults to `N/A` if null) |
| `standard_cost` | `DECIMAL(19,4)` | YES | Manufacturing cost |
| `list_price` | `DECIMAL(19,4)` | YES | Published retail price |
| `size` | `NVARCHAR(5)` | YES | Size code (defaults to `N/A` if null) |
| `weight` | `DECIMAL(8,2)` | YES | Weight in kg |
| `product_line` | `NCHAR(2)` | YES | Product line code (`R`=Road, `M`=Mountain, `T`=Touring, `S`=Standard) |
| `product_class` | `NCHAR(2)` | YES | Class (`H`=High, `M`=Medium, `L`=Low) |
| `product_style` | `NCHAR(2)` | YES | Style (`W`=Womens, `M`=Mens, `U`=Universal) |
| `subcategory_id` | `INT` | YES | FK to subcategory (natural key) |
| `subcategory_name` | `NVARCHAR(50)` | YES | Subcategory name (denormalised from `silver.product_subcategory`) |
| `category_id` | `INT` | YES | Parent category ID |
| `sell_start_date` | `DATE` | YES | Date product became available |
| `sell_end_date` | `DATE` | YES | Date product was discontinued for sale |
| `discontinued_date` | `DATE` | YES | Date product was permanently discontinued |
| `is_active` | `BIT` (computed) | NO | `1` if `discontinued_date IS NULL` |
| `_silver_load_ts` | `DATETIME2` | YES | Timestamp of the Silver transform run |

**Source:** `silver.product` JOIN `silver.product_subcategory`

---

## 5. `fact_sales`

**Description:** Grain = one row per sales order line item. Contains all sales measures and references to all dimension tables.

| Column | Data Type | Nullable | Description |
|--------|-----------|----------|-------------|
| `sales_fact_sk` | `BIGINT` | NO | **PK.** Surrogate key (IDENTITY) |
| `sales_order_id` | `INT` | NO | Source sales order ID (degenerate) |
| `sales_order_detail_id` | `INT` | NO | Source order detail ID (degenerate, for lineage) |
| `customer_sk` | `INT` | NO | **FK** → `dim_customer.customer_sk` |
| `product_sk` | `INT` | NO | **FK** → `dim_product.product_sk` |
| `territory_sk` | `INT` | NO | **FK** → `dim_territory.territory_sk` |
| `order_date_key` | `INT` | NO | **FK** → `dim_date.date_key` (order placed) |
| `ship_date_key` | `INT` | YES | **FK** → `dim_date.date_key` (order shipped) |
| `due_date_key` | `INT` | YES | **FK** → `dim_date.date_key` (due date) |
| `sales_order_number` | `NVARCHAR(25)` | NO | Degenerate dimension — human-readable order number |
| `is_online_order` | `BIT` | NO | `1` if order placed online |
| `order_status` | `NVARCHAR(20)` | YES | Order status text (e.g. `Shipped`) |
| `order_qty` | `SMALLINT` | NO | Quantity ordered |
| `unit_price` | `DECIMAL(19,4)` | NO | Price per unit at time of sale |
| `unit_price_discount` | `DECIMAL(5,4)` | NO | Discount rate (0.00–1.00) |
| `standard_cost` | `DECIMAL(19,4)` | YES | Manufacturing cost (from dim_product) |
| `list_price` | `DECIMAL(19,4)` | YES | List price (from dim_product) |
| `line_total` | `DECIMAL(38,6)` | NO | `order_qty × unit_price × (1 − discount)` (source-computed) |
| `revenue` | `DECIMAL(19,4)` | NO | Net revenue (Silver-derived) |
| `gross_profit` | `DECIMAL(19,4)` (computed) | NO | `revenue − (standard_cost × order_qty)` |
| `freight` | `DECIMAL(19,4)` | YES | Freight cost allocated to order |
| `tax_amount` | `DECIMAL(19,4)` | YES | Tax amount on order |
| `total_due` | `DECIMAL(19,4)` | YES | Total amount due including freight and tax |
| `_silver_load_ts` | `DATETIME2` | YES | Timestamp of the Silver transform run |

**Source:** `silver.sales_order_detail` JOIN `silver.sales_order_header` + surrogate key lookups from Gold dims.

---

## 6. Lineage Overview

```
AdventureWorks2022 (OLTP)
        │
        │  scripts/bronze/load_bronze.py  (full refresh, 9 tables)
        ▼
  [DataWarehouse].[bronze].*
        │
        │  scripts/silver/transform_silver.py  (cleanse, standardise, join, date dim)
        ▼
  [DataWarehouse].[silver].*
        │
        │  scripts/gold/ddl_gold.sql    (DDL — run once)
        │  scripts/gold/load_gold.sql   (TRUNCATE + INSERT, surrogate key lookups)
        ▼
  [DataWarehouse].[gold].*
        │
        │  Power BI Desktop
        ▼
  Reports & Dashboards
```
