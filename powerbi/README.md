# Power BI — Connection Guide & DAX Reference

This guide explains how to connect Power BI Desktop to the Gold layer of the AdventureWorks Data Warehouse and provides a library of useful DAX measures.

---

## 1. Prerequisites

| Requirement | Detail |
|-------------|--------|
| Power BI Desktop | Latest version (free download from Microsoft) |
| SQL Server | Local or remote instance with the `DataWarehouse` database populated |
| ODBC Driver | **ODBC Driver 18 for SQL Server** (or 17) installed |
| Network access | TCP port 1433 open to the SQL Server instance |

---

## 2. Connecting to SQL Server (DirectQuery or Import)

### Option A — SQL Server connector (recommended)

1. Open Power BI Desktop → **Home → Get Data → SQL Server**.
2. Enter the **Server** name (e.g. `localhost` or `myserver\SQLEXPRESS`).
3. Enter the **Database** name: `DataWarehouse`.
4. Select **Data Connectivity mode:**
   - **Import** — loads data into Power BI's in-memory cache. Fastest queries; requires scheduled refresh.
   - **DirectQuery** — queries SQL Server live. Always up-to-date; slower for large datasets.
5. Choose **Windows** or **SQL Server** authentication.
6. In the Navigator, tick the following Gold tables:

```
gold.dim_date
gold.dim_customer
gold.dim_product
gold.dim_territory
gold.fact_sales
```

7. Click **Transform Data** to open Power Query Editor, then **Close & Apply**.

### Option B — Using a DirectQuery connection string

In **Advanced options**, paste:

```sql
SELECT * FROM [gold].[fact_sales]
```

(Repeat for each dimension table.)

---

## 3. Recommended Data Model Relationships

Set up the following relationships in **Model view** (all are single-direction, many-to-one):

| From (fact_sales) | To (dimension) | Cardinality |
|-------------------|----------------|-------------|
| `customer_sk` | `dim_customer.customer_sk` | Many-to-One |
| `product_sk` | `dim_product.product_sk` | Many-to-One |
| `territory_sk` | `dim_territory.territory_sk` | Many-to-One |
| `order_date_key` | `dim_date.date_key` | Many-to-One (**active**) |
| `ship_date_key` | `dim_date.date_key` | Many-to-One (inactive — use USERELATIONSHIP) |
| `due_date_key` | `dim_date.date_key` | Many-to-One (inactive) |

> **Tip:** Mark `dim_date` as the **Date Table** (right-click → Mark as date table → select `full_date`) to unlock native time-intelligence functions.

---

## 4. DAX Measures Library

Paste these measures into a dedicated `_Measures` table (create with **Enter Data**).

### Sales Measures

```dax
-- Total Revenue
Total Revenue =
SUM( fact_sales[revenue] )

-- Total Orders
Total Orders =
DISTINCTCOUNT( fact_sales[sales_order_id] )

-- Total Units Sold
Total Units Sold =
SUM( fact_sales[order_qty] )

-- Average Order Value
Avg Order Value =
DIVIDE(
    SUMX(
        VALUES( fact_sales[sales_order_id] ),
        CALCULATE( SUM( fact_sales[revenue] ) )
    ),
    DISTINCTCOUNT( fact_sales[sales_order_id] )
)

-- Gross Profit
Gross Profit =
SUM( fact_sales[gross_profit] )

-- Gross Margin %
Gross Margin % =
DIVIDE( [Gross Profit], [Total Revenue], 0 )
```

### Time-Intelligence Measures

```dax
-- Revenue MTD (Month-to-Date)
Revenue MTD =
TOTALMTD( [Total Revenue], dim_date[full_date] )

-- Revenue YTD (Year-to-Date)
Revenue YTD =
TOTALYTD( [Total Revenue], dim_date[full_date] )

-- Revenue PYTD (Prior Year-to-Date)
Revenue PYTD =
CALCULATE(
    [Revenue YTD],
    SAMEPERIODLASTYEAR( dim_date[full_date] )
)

-- YoY Revenue Growth %
YoY Revenue Growth % =
DIVIDE( [Revenue YTD] - [Revenue PYTD], [Revenue PYTD], 0 )

-- Revenue Last 12 Months (Rolling)
Revenue L12M =
CALCULATE(
    [Total Revenue],
    DATESINPERIOD(
        dim_date[full_date],
        LASTDATE( dim_date[full_date] ),
        -12,
        MONTH
    )
)

-- Revenue Prior Month
Revenue Prior Month =
CALCULATE(
    [Total Revenue],
    PREVIOUSMONTH( dim_date[full_date] )
)

-- MoM Revenue Change %
MoM Revenue Change % =
DIVIDE( [Total Revenue] - [Revenue Prior Month], [Revenue Prior Month], 0 )
```

### Customer Measures

```dax
-- Unique Customers
Unique Customers =
DISTINCTCOUNT( fact_sales[customer_sk] )

-- Revenue per Customer
Revenue per Customer =
DIVIDE( [Total Revenue], [Unique Customers], 0 )

-- Online Order Revenue
Online Revenue =
CALCULATE(
    [Total Revenue],
    fact_sales[is_online_order] = TRUE()
)

-- Online Order %
Online Revenue % =
DIVIDE( [Online Revenue], [Total Revenue], 0 )
```

### Product Measures

```dax
-- Top Product Revenue (used in TOPN visuals)
Top 10 Product Revenue =
CALCULATE(
    [Total Revenue],
    TOPN( 10, ALL( dim_product[product_name] ), [Total Revenue] )
)

-- Avg Unit Price
Avg Unit Price =
AVERAGE( fact_sales[unit_price] )

-- Avg Discount %
Avg Discount % =
AVERAGE( fact_sales[unit_price_discount] )
```

---

## 5. Suggested Report Pages

| Page | Key Visuals |
|------|-------------|
| **Executive Summary** | Revenue KPI card, YoY growth, Gross Margin %, Orders by territory map |
| **Sales Trends** | Line chart Revenue YTD vs PYTD, Revenue L12M area chart |
| **Product Analysis** | Bar chart top 10 products, matrix by category/subcategory, price vs cost scatter |
| **Customer Insights** | Revenue per customer, online vs offline split, customer geography heat map |
| **Territory Performance** | Map visual, territory rank table, MoM change by region |

---

## 6. Scheduled Refresh (Power BI Service)

1. Publish the `.pbix` file to Power BI Service.
2. Go to **Dataset settings → Data source credentials** and enter SQL Server credentials.
3. Under **Scheduled refresh**, configure the refresh frequency to match your pipeline schedule (e.g. daily at 06:00).
4. Enable **Keep your data up to date** notifications.

> For live/streaming use cases, consider DirectQuery mode or Composite Models.
