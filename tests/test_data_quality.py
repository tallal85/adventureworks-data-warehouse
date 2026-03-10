"""
Data Quality Tests — AdventureWorks Data Warehouse
====================================================
20 automated checks covering:
  - Row counts (Bronze vs Silver, Silver vs Gold)
  - Null checks on mandatory columns
  - Duplicate primary/surrogate key checks
  - Referential integrity (fact → dims)
  - Business rule validations (measures, dates, ranges)
  - Date dimension completeness

Run with pytest:
    pytest tests/test_data_quality.py -v

Prerequisites:
  - DataWarehouse database populated (bronze → silver → gold)
  - CONN_STR environment variable set, or defaults to localhost trusted connection
"""

import os
import pytest
import pandas as pd
from sqlalchemy import create_engine, text

# ─── Connection ────────────────────────────────────────────────────────────────
CONN_STR = os.getenv(
    "DW_CONN_STR",
    "mssql+pyodbc:///?odbc_connect="
    "DRIVER={ODBC Driver 18 for SQL Server};"
    "SERVER=localhost;"
    "DATABASE=DataWarehouse;"
    "Trusted_Connection=yes;"
    "TrustServerCertificate=yes;",
)


@pytest.fixture(scope="session")
def engine():
    eng = create_engine(CONN_STR, fast_executemany=True)
    yield eng
    eng.dispose()


def query(engine, sql: str) -> pd.DataFrame:
    return pd.read_sql(text(sql), engine)


def scalar(engine, sql: str):
    with engine.connect() as conn:
        result = conn.execute(text(sql))
        return result.scalar()


# =============================================================================
# CHECK 1 — Bronze row count: SalesOrderHeader must have data
# =============================================================================
def test_bronze_sales_order_header_not_empty(engine):
    count = scalar(engine, "SELECT COUNT(*) FROM [bronze].[SalesOrderHeader]")
    assert count > 0, "bronze.SalesOrderHeader is empty — Bronze load may have failed"


# =============================================================================
# CHECK 2 — Bronze row count: SalesOrderDetail must have more rows than Header
# =============================================================================
def test_bronze_detail_exceeds_header(engine):
    header = scalar(engine, "SELECT COUNT(*) FROM [bronze].[SalesOrderHeader]")
    detail = scalar(engine, "SELECT COUNT(*) FROM [bronze].[SalesOrderDetail]")
    assert detail > header, (
        f"Expected detail ({detail}) > header ({header})"
    )


# =============================================================================
# CHECK 3 — Silver row count parity: silver.sales_order_header ≈ bronze
# =============================================================================
def test_silver_header_row_count_matches_bronze(engine):
    bronze = scalar(engine, "SELECT COUNT(*) FROM [bronze].[SalesOrderHeader]")
    silver = scalar(engine, "SELECT COUNT(*) FROM [silver].[sales_order_header]")
    tolerance = 0.01  # allow up to 1% variance (deduplication)
    diff_ratio = abs(bronze - silver) / max(bronze, 1)
    assert diff_ratio <= tolerance, (
        f"Row count mismatch: bronze={bronze}, silver={silver} (>{tolerance*100:.0f}% variance)"
    )


# =============================================================================
# CHECK 4 — Silver no duplicate sales_order_detail_id
# =============================================================================
def test_silver_no_duplicate_order_detail_id(engine):
    dupes = scalar(engine, """
        SELECT COUNT(*)
        FROM (
            SELECT sales_order_detail_id, COUNT(*) AS cnt
            FROM [silver].[sales_order_detail]
            GROUP BY sales_order_detail_id
            HAVING COUNT(*) > 1
        ) d
    """)
    assert dupes == 0, f"Found {dupes} duplicate sales_order_detail_id values in silver"


# =============================================================================
# CHECK 5 — Silver no duplicate customer_id
# =============================================================================
def test_silver_no_duplicate_customer_id(engine):
    dupes = scalar(engine, """
        SELECT COUNT(*)
        FROM (
            SELECT customer_id, COUNT(*) AS cnt
            FROM [silver].[customer]
            GROUP BY customer_id
            HAVING COUNT(*) > 1
        ) d
    """)
    assert dupes == 0, f"Found {dupes} duplicate customer_id values in silver"


# =============================================================================
# CHECK 6 — Silver no duplicate product_id
# =============================================================================
def test_silver_no_duplicate_product_id(engine):
    dupes = scalar(engine, """
        SELECT COUNT(*)
        FROM (
            SELECT product_id, COUNT(*) AS cnt
            FROM [silver].[product]
            GROUP BY product_id
            HAVING COUNT(*) > 1
        ) d
    """)
    assert dupes == 0, f"Found {dupes} duplicate product_id values in silver"


# =============================================================================
# CHECK 7 — Silver: no NULL order_date in sales_order_header
# =============================================================================
def test_silver_no_null_order_date(engine):
    nulls = scalar(engine, """
        SELECT COUNT(*) FROM [silver].[sales_order_header]
        WHERE order_date IS NULL
    """)
    assert nulls == 0, f"Found {nulls} NULL order_date values in silver.sales_order_header"


# =============================================================================
# CHECK 8 — Silver: no NULL customer_id in sales_order_header
# =============================================================================
def test_silver_no_null_customer_id_in_header(engine):
    nulls = scalar(engine, """
        SELECT COUNT(*) FROM [silver].[sales_order_header]
        WHERE customer_id IS NULL
    """)
    assert nulls == 0, f"Found {nulls} NULL customer_id in silver.sales_order_header"


# =============================================================================
# CHECK 9 — Silver: no negative revenue in sales_order_detail
# =============================================================================
def test_silver_no_negative_revenue(engine):
    bad = scalar(engine, """
        SELECT COUNT(*) FROM [silver].[sales_order_detail]
        WHERE revenue < 0
    """)
    assert bad == 0, f"Found {bad} rows with negative revenue in silver.sales_order_detail"


# =============================================================================
# CHECK 10 — Silver: order_qty must be >= 1
# =============================================================================
def test_silver_order_qty_positive(engine):
    bad = scalar(engine, """
        SELECT COUNT(*) FROM [silver].[sales_order_detail]
        WHERE order_qty < 1
    """)
    assert bad == 0, f"Found {bad} rows with order_qty < 1 in silver.sales_order_detail"


# =============================================================================
# CHECK 11 — Gold: dim_date has no gaps in date sequence
# =============================================================================
def test_gold_dim_date_no_gaps(engine):
    result = query(engine, """
        SELECT
            MIN(full_date) AS min_dt,
            MAX(full_date) AS max_dt,
            COUNT(*)       AS cnt
        FROM [gold].[dim_date]
    """)
    min_dt  = pd.to_datetime(result["min_dt"].iloc[0])
    max_dt  = pd.to_datetime(result["max_dt"].iloc[0])
    cnt     = int(result["cnt"].iloc[0])
    expected = (max_dt - min_dt).days + 1
    assert cnt == expected, (
        f"Date dimension has gaps: {cnt} rows but expected {expected} ({min_dt.date()} → {max_dt.date()})"
    )


# =============================================================================
# CHECK 12 — Gold: dim_date date_key format is YYYYMMDD (8 digits)
# =============================================================================
def test_gold_dim_date_key_format(engine):
    bad = scalar(engine, """
        SELECT COUNT(*) FROM [gold].[dim_date]
        WHERE LEN(CAST(date_key AS VARCHAR)) != 8
           OR date_key < 19000101
           OR date_key > 21001231
    """)
    assert bad == 0, f"Found {bad} invalid date_key values in gold.dim_date"


# =============================================================================
# CHECK 13 — Gold: fact_sales no orphan customer_sk
# =============================================================================
def test_gold_fact_sales_no_orphan_customer(engine):
    orphans = scalar(engine, """
        SELECT COUNT(*) FROM [gold].[fact_sales] f
        WHERE NOT EXISTS (
            SELECT 1 FROM [gold].[dim_customer] dc
            WHERE dc.customer_sk = f.customer_sk
        )
    """)
    assert orphans == 0, f"Found {orphans} fact rows with no matching dim_customer"


# =============================================================================
# CHECK 14 — Gold: fact_sales no orphan product_sk
# =============================================================================
def test_gold_fact_sales_no_orphan_product(engine):
    orphans = scalar(engine, """
        SELECT COUNT(*) FROM [gold].[fact_sales] f
        WHERE NOT EXISTS (
            SELECT 1 FROM [gold].[dim_product] dp
            WHERE dp.product_sk = f.product_sk
        )
    """)
    assert orphans == 0, f"Found {orphans} fact rows with no matching dim_product"


# =============================================================================
# CHECK 15 — Gold: fact_sales no orphan territory_sk
# =============================================================================
def test_gold_fact_sales_no_orphan_territory(engine):
    orphans = scalar(engine, """
        SELECT COUNT(*) FROM [gold].[fact_sales] f
        WHERE NOT EXISTS (
            SELECT 1 FROM [gold].[dim_territory] dt
            WHERE dt.territory_sk = f.territory_sk
        )
    """)
    assert orphans == 0, f"Found {orphans} fact rows with no matching dim_territory"


# =============================================================================
# CHECK 16 — Gold: fact_sales order_date_key resolves to valid dim_date
# =============================================================================
def test_gold_fact_sales_order_date_key_valid(engine):
    orphans = scalar(engine, """
        SELECT COUNT(*) FROM [gold].[fact_sales] f
        WHERE NOT EXISTS (
            SELECT 1 FROM [gold].[dim_date] dd
            WHERE dd.date_key = f.order_date_key
        )
    """)
    assert orphans == 0, f"Found {orphans} fact rows with invalid order_date_key"


# =============================================================================
# CHECK 17 — Gold: fact_sales unit_price > 0 for all rows
# =============================================================================
def test_gold_fact_sales_unit_price_positive(engine):
    bad = scalar(engine, """
        SELECT COUNT(*) FROM [gold].[fact_sales]
        WHERE unit_price <= 0
    """)
    assert bad == 0, f"Found {bad} fact rows with unit_price <= 0"


# =============================================================================
# CHECK 18 — Gold: fact_sales revenue aligns with qty * price
# =============================================================================
def test_gold_fact_sales_revenue_formula(engine):
    bad = scalar(engine, """
        SELECT COUNT(*) FROM [gold].[fact_sales]
        WHERE ABS(revenue - (order_qty * unit_price * (1 - unit_price_discount))) > 0.01
    """)
    assert bad == 0, f"Found {bad} rows where revenue deviates from qty*price*(1-discount)"


# =============================================================================
# CHECK 19 — Gold: dim_product has no NULL product_name
# =============================================================================
def test_gold_dim_product_no_null_name(engine):
    nulls = scalar(engine, """
        SELECT COUNT(*) FROM [gold].[dim_product]
        WHERE product_name IS NULL OR LTRIM(RTRIM(product_name)) = ''
    """)
    assert nulls == 0, f"Found {nulls} NULL/empty product_name in gold.dim_product"


# =============================================================================
# CHECK 20 — Gold: fact_sales total row count is reasonable (> 1000)
# =============================================================================
def test_gold_fact_sales_minimum_row_count(engine):
    count = scalar(engine, "SELECT COUNT(*) FROM [gold].[fact_sales]")
    assert count > 1_000, (
        f"gold.fact_sales has only {count} rows — expected > 1,000 for AdventureWorks"
    )
