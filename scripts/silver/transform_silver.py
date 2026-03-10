"""
Silver Layer: Cleanse, Standardize, Enrich, and Generate Date Dimension
========================================================================
Reads from Bronze schema, applies transformations, and writes to Silver schema.

Transformations applied:
  - Null handling / default substitution
  - String trimming and title-casing
  - Type casting and date normalisation
  - Deduplication via ROW_NUMBER logic
  - Column renaming to snake_case standards
  - Business-rule derivations (full_name, order_year, etc.)
  - Generation of a complete dim_date spanning the sales history
"""

import logging
from datetime import datetime, timezone, date

import numpy as np
import pandas as pd
from sqlalchemy import create_engine, text

# ─── Logging ──────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)

# ─── Connection ────────────────────────────────────────────────────────────────
CONN_STR = (
    "mssql+pyodbc:///?odbc_connect="
    "DRIVER={ODBC Driver 18 for SQL Server};"
    "SERVER=localhost;"
    "DATABASE=DataWarehouse;"
    "Trusted_Connection=yes;"
    "TrustServerCertificate=yes;"
)

BRONZE = "bronze"
SILVER = "silver"
LOAD_TS = datetime.now(timezone.utc)


# ─── Helpers ──────────────────────────────────────────────────────────────────

def read_bronze(engine, table: str) -> pd.DataFrame:
    df = pd.read_sql(f"SELECT * FROM [{BRONZE}].[{table}]", engine)
    # Drop internal metadata cols before processing
    df.drop(columns=[c for c in df.columns if c.startswith("_")], inplace=True)
    return df


def write_silver(engine, df: pd.DataFrame, table: str) -> None:
    df["_silver_load_ts"] = LOAD_TS
    with engine.begin() as conn:
        conn.execute(
            text(f"IF OBJECT_ID('[{SILVER}].[{table}]', 'U') IS NOT NULL "
                 f"TRUNCATE TABLE [{SILVER}].[{table}]")
        )
    df.to_sql(
        name=table,
        schema=SILVER,
        con=engine,
        if_exists="append",
        index=False,
        chunksize=5_000,
        method="multi",
    )
    logger.info("  ✓ %d rows → [%s].[%s]", len(df), SILVER, table)


def ensure_schema(engine, schema: str) -> None:
    with engine.begin() as conn:
        conn.execute(
            text(f"IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = :s) "
                 f"EXEC('CREATE SCHEMA [{schema}]')")
            .bindparams(s=schema)
        )
    logger.info("Schema [%s] ready.", schema)


def clean_strings(df: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    for col in cols:
        if col in df.columns:
            df[col] = df[col].astype(str).str.strip().str.title().replace("Nan", np.nan)
    return df


def safe_date(df: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    for col in cols:
        if col in df.columns:
            df[col] = pd.to_datetime(df[col], errors="coerce").dt.normalize()
    return df


# ─── Transformation Functions ─────────────────────────────────────────────────

def transform_person(engine) -> pd.DataFrame:
    logger.info("Transforming: Person")
    df = read_bronze(engine, "Person")

    df = clean_strings(df, ["FirstName", "MiddleName", "LastName", "Suffix", "Title"])

    df["full_name"] = (
        df["FirstName"].fillna("") + " " +
        df["MiddleName"].fillna("").str.strip(".") + " " +
        df["LastName"].fillna("")
    ).str.strip().str.replace(r"\s+", " ", regex=True)

    df.rename(columns={
        "BusinessEntityID": "person_id",
        "FirstName":        "first_name",
        "MiddleName":       "middle_name",
        "LastName":         "last_name",
        "PersonType":       "person_type",
        "Title":            "title",
        "Suffix":           "suffix",
        "EmailPromotion":   "email_promotion",
    }, inplace=True)

    df.drop_duplicates(subset=["person_id"], keep="first", inplace=True)
    return df[[
        "person_id", "person_type", "title",
        "first_name", "middle_name", "last_name",
        "suffix", "full_name", "email_promotion",
    ]]


def transform_address(engine) -> pd.DataFrame:
    logger.info("Transforming: Address")
    df = read_bronze(engine, "Address")

    df = clean_strings(df, ["AddressLine1", "AddressLine2", "City", "PostalCode"])

    df.rename(columns={
        "AddressID":       "address_id",
        "AddressLine1":    "address_line1",
        "AddressLine2":    "address_line2",
        "City":            "city",
        "StateProvinceID": "state_province_id",
        "PostalCode":      "postal_code",
    }, inplace=True)

    df["address_line2"] = df["address_line2"].fillna("")
    df.drop_duplicates(subset=["address_id"], keep="first", inplace=True)
    return df[["address_id", "address_line1", "address_line2", "city", "state_province_id", "postal_code"]]


def transform_state_province(engine) -> pd.DataFrame:
    logger.info("Transforming: StateProvince")
    df = read_bronze(engine, "StateProvince")

    df = clean_strings(df, ["Name", "StateProvinceCode", "CountryRegionCode"])

    df.rename(columns={
        "StateProvinceID":   "state_province_id",
        "StateProvinceCode": "state_province_code",
        "Name":              "state_province_name",
        "CountryRegionCode": "country_region_code",
        "TerritoryID":       "territory_id",
    }, inplace=True)

    df.drop_duplicates(subset=["state_province_id"], keep="first", inplace=True)
    return df[["state_province_id", "state_province_code", "state_province_name", "country_region_code", "territory_id"]]


def transform_customer(engine) -> pd.DataFrame:
    logger.info("Transforming: Customer")
    df = read_bronze(engine, "Customer")

    df.rename(columns={
        "CustomerID":  "customer_id",
        "PersonID":    "person_id",
        "StoreID":     "store_id",
        "TerritoryID": "territory_id",
        "AccountNumber": "account_number",
    }, inplace=True)

    df["person_id"]    = df["person_id"].fillna(-1).astype(int)
    df["store_id"]     = df["store_id"].fillna(-1).astype(int)
    df["territory_id"] = df["territory_id"].fillna(-1).astype(int)
    df.drop_duplicates(subset=["customer_id"], keep="first", inplace=True)
    return df[["customer_id", "person_id", "store_id", "territory_id", "account_number"]]


def transform_sales_territory(engine) -> pd.DataFrame:
    logger.info("Transforming: SalesTerritory")
    df = read_bronze(engine, "SalesTerritory")

    df = clean_strings(df, ["Name", "CountryRegionCode", "Group"])

    df.rename(columns={
        "TerritoryID":       "territory_id",
        "Name":              "territory_name",
        "CountryRegionCode": "country_region_code",
        "Group":             "territory_group",
        "SalesYTD":          "sales_ytd",
        "SalesLastYear":     "sales_last_year",
        "CostYTD":           "cost_ytd",
        "CostLastYear":      "cost_last_year",
    }, inplace=True)

    df.drop_duplicates(subset=["territory_id"], keep="first", inplace=True)
    return df[["territory_id", "territory_name", "country_region_code", "territory_group"]]


def transform_product_subcategory(engine) -> pd.DataFrame:
    logger.info("Transforming: ProductSubcategory")
    df = read_bronze(engine, "ProductSubcategory")

    df = clean_strings(df, ["Name"])
    df.rename(columns={
        "ProductSubcategoryID": "subcategory_id",
        "ProductCategoryID":    "category_id",
        "Name":                 "subcategory_name",
    }, inplace=True)

    df.drop_duplicates(subset=["subcategory_id"], keep="first", inplace=True)
    return df[["subcategory_id", "category_id", "subcategory_name"]]


def transform_product(engine) -> pd.DataFrame:
    logger.info("Transforming: Product")
    df = read_bronze(engine, "Product")

    df = clean_strings(df, ["Name", "ProductNumber", "Color", "Size", "SizeUnitMeasureCode",
                             "WeightUnitMeasureCode", "ProductLine", "Class", "Style"])
    df = safe_date(df, ["SellStartDate", "SellEndDate", "DiscontinuedDate"])

    df.rename(columns={
        "ProductID":              "product_id",
        "Name":                   "product_name",
        "ProductNumber":          "product_number",
        "Color":                  "color",
        "StandardCost":           "standard_cost",
        "ListPrice":              "list_price",
        "Size":                   "size",
        "Weight":                 "weight",
        "ProductSubcategoryID":   "subcategory_id",
        "ProductModelID":         "product_model_id",
        "SellStartDate":          "sell_start_date",
        "SellEndDate":            "sell_end_date",
        "DiscontinuedDate":       "discontinued_date",
        "ProductLine":            "product_line",
        "Class":                  "product_class",
        "Style":                  "product_style",
    }, inplace=True)

    df["subcategory_id"]   = df["subcategory_id"].fillna(-1).astype(int)
    df["product_model_id"] = df["product_model_id"].fillna(-1).astype(int)
    df["color"]            = df["color"].fillna("N/A")
    df["size"]             = df["size"].fillna("N/A")

    df.drop_duplicates(subset=["product_id"], keep="first", inplace=True)
    return df[[
        "product_id", "product_name", "product_number",
        "color", "standard_cost", "list_price",
        "size", "weight", "subcategory_id", "product_model_id",
        "sell_start_date", "sell_end_date", "discontinued_date",
        "product_line", "product_class", "product_style",
    ]]


def transform_sales_order_header(engine) -> pd.DataFrame:
    logger.info("Transforming: SalesOrderHeader")
    df = read_bronze(engine, "SalesOrderHeader")

    df = safe_date(df, ["OrderDate", "DueDate", "ShipDate"])
    df = clean_strings(df, ["Status", "PurchaseOrderNumber", "AccountNumber"])

    df.rename(columns={
        "SalesOrderID":        "sales_order_id",
        "RevisionNumber":      "revision_number",
        "OrderDate":           "order_date",
        "DueDate":             "due_date",
        "ShipDate":            "ship_date",
        "Status":              "order_status",
        "OnlineOrderFlag":     "is_online_order",
        "SalesOrderNumber":    "sales_order_number",
        "PurchaseOrderNumber": "purchase_order_number",
        "AccountNumber":       "account_number",
        "CustomerID":          "customer_id",
        "SalesPersonID":       "sales_person_id",
        "TerritoryID":         "territory_id",
        "SubTotal":            "sub_total",
        "TaxAmt":              "tax_amount",
        "Freight":             "freight",
        "TotalDue":            "total_due",
    }, inplace=True)

    df["order_year"]  = df["order_date"].dt.year
    df["order_month"] = df["order_date"].dt.month
    df["order_quarter"] = df["order_date"].dt.quarter

    df["sales_person_id"] = df["sales_person_id"].fillna(-1).astype(int)
    df["territory_id"]    = df["territory_id"].fillna(-1).astype(int)

    df.drop_duplicates(subset=["sales_order_id"], keep="first", inplace=True)
    return df[[
        "sales_order_id", "revision_number", "order_date", "due_date", "ship_date",
        "order_status", "is_online_order", "sales_order_number", "purchase_order_number",
        "account_number", "customer_id", "sales_person_id", "territory_id",
        "sub_total", "tax_amount", "freight", "total_due",
        "order_year", "order_month", "order_quarter",
    ]]


def transform_sales_order_detail(engine) -> pd.DataFrame:
    logger.info("Transforming: SalesOrderDetail")
    df = read_bronze(engine, "SalesOrderDetail")

    df.rename(columns={
        "SalesOrderID":          "sales_order_id",
        "SalesOrderDetailID":    "sales_order_detail_id",
        "CarrierTrackingNumber": "carrier_tracking_number",
        "OrderQty":              "order_qty",
        "ProductID":             "product_id",
        "SpecialOfferID":        "special_offer_id",
        "UnitPrice":             "unit_price",
        "UnitPriceDiscount":     "unit_price_discount",
        "LineTotal":             "line_total",
    }, inplace=True)

    df["unit_price_discount"] = df["unit_price_discount"].fillna(0.0)
    df["carrier_tracking_number"] = df["carrier_tracking_number"].fillna("N/A")
    df["revenue"] = df["order_qty"] * df["unit_price"] * (1 - df["unit_price_discount"])

    df.drop_duplicates(subset=["sales_order_detail_id"], keep="first", inplace=True)
    return df[[
        "sales_order_id", "sales_order_detail_id",
        "carrier_tracking_number", "order_qty",
        "product_id", "special_offer_id",
        "unit_price", "unit_price_discount",
        "line_total", "revenue",
    ]]


def generate_date_dimension(engine) -> pd.DataFrame:
    """
    Build a complete date dimension spanning all order dates in SalesOrderHeader,
    with calendar, fiscal year (July start), and ISO week attributes.
    """
    logger.info("Generating: Date Dimension")

    df_orders = pd.read_sql(
        f"SELECT MIN(OrderDate) AS min_dt, MAX(OrderDate) AS max_dt FROM [{BRONZE}].[SalesOrderHeader]",
        engine,
    )
    min_dt = pd.to_datetime(df_orders["min_dt"].iloc[0]).date()
    max_dt = pd.to_datetime(df_orders["max_dt"].iloc[0]).date()

    # Extend by a year on each side for safety
    start = date(min_dt.year - 1, 1, 1)
    end   = date(max_dt.year + 1, 12, 31)

    dates = pd.date_range(start=start, end=end, freq="D")
    df = pd.DataFrame({"full_date": dates})

    df["date_key"]          = df["full_date"].dt.strftime("%Y%m%d").astype(int)
    df["year"]              = df["full_date"].dt.year
    df["quarter"]           = df["full_date"].dt.quarter
    df["month"]             = df["full_date"].dt.month
    df["month_name"]        = df["full_date"].dt.strftime("%B")
    df["month_short"]       = df["full_date"].dt.strftime("%b")
    df["week_of_year"]      = df["full_date"].dt.isocalendar().week.astype(int)
    df["day_of_year"]       = df["full_date"].dt.day_of_year
    df["day_of_month"]      = df["full_date"].dt.day
    df["day_of_week"]       = df["full_date"].dt.dayofweek + 1   # 1=Mon … 7=Sun
    df["day_name"]          = df["full_date"].dt.strftime("%A")
    df["day_short"]         = df["full_date"].dt.strftime("%a")
    df["is_weekend"]        = df["full_date"].dt.dayofweek >= 5
    df["is_weekday"]        = ~df["is_weekend"]
    df["year_month"]        = df["full_date"].dt.strftime("%Y-%m")
    df["year_quarter"]      = df["year"].astype(str) + "-Q" + df["quarter"].astype(str)
    # Fiscal year: starts July 1
    df["fiscal_year"]       = df["full_date"].apply(
        lambda d: d.year if d.month >= 7 else d.year - 1
    )
    df["fiscal_quarter"]    = ((df["month"] - 7) % 12 // 3 + 1)
    df["fiscal_year_label"] = "FY" + df["fiscal_year"].astype(str)

    logger.info("  ✓ Date dimension: %d rows (%s → %s)", len(df), start, end)
    return df


# ─── Main ─────────────────────────────────────────────────────────────────────

def main() -> None:
    logger.info("=== Silver Transform Started ===")
    engine = create_engine(CONN_STR, fast_executemany=True)
    ensure_schema(engine, SILVER)

    transformations = [
        ("person",              transform_person),
        ("address",             transform_address),
        ("state_province",      transform_state_province),
        ("customer",            transform_customer),
        ("sales_territory",     transform_sales_territory),
        ("product_subcategory", transform_product_subcategory),
        ("product",             transform_product),
        ("sales_order_header",  transform_sales_order_header),
        ("sales_order_detail",  transform_sales_order_detail),
    ]

    for tgt_table, transform_fn in transformations:
        try:
            df = transform_fn(engine)
            write_silver(engine, df, tgt_table)
        except Exception as exc:
            logger.error("FAILED transforming %s: %s", tgt_table, exc, exc_info=True)

    # Date dimension (generated, not sourced from Bronze)
    try:
        df_date = generate_date_dimension(engine)
        write_silver(engine, df_date, "date_dimension")
    except Exception as exc:
        logger.error("FAILED generating date dimension: %s", exc, exc_info=True)

    logger.info("=== Silver Transform Finished ===")


if __name__ == "__main__":
    main()
