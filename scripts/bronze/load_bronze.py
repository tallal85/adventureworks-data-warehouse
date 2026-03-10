"""
Bronze Layer: Full Refresh Load from AdventureWorks Source
==========================================================
Extracts 9 AdventureWorks tables from source SQL Server into the Bronze schema.
- Full refresh strategy (truncate and reload)
- Adds metadata columns: _source_system, _load_timestamp, _batch_id
- Uses SQLAlchemy + pandas for portability
"""

import os
import uuid
import logging
from datetime import datetime, timezone

import pandas as pd
from sqlalchemy import create_engine, text

# ─── Logging ──────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)

# ─── Connection Strings ────────────────────────────────────────────────────────
# Adjust driver name if needed (e.g. "ODBC Driver 17 for SQL Server")
SOURCE_CONN = (
    "mssql+pyodbc:///?odbc_connect="
    "DRIVER={ODBC Driver 18 for SQL Server};"
    "SERVER=localhost;"
    "DATABASE=AdventureWorks2022;"
    "Trusted_Connection=yes;"
    "TrustServerCertificate=yes;"
)

TARGET_CONN = (
    "mssql+pyodbc:///?odbc_connect="
    "DRIVER={ODBC Driver 18 for SQL Server};"
    "SERVER=localhost;"
    "DATABASE=DataWarehouse;"
    "Trusted_Connection=yes;"
    "TrustServerCertificate=yes;"
)

# ─── Tables to Extract ─────────────────────────────────────────────────────────
# (source_schema, source_table) → bronze_table_name
TABLES = {
    ("Sales",      "SalesOrderHeader"):     "SalesOrderHeader",
    ("Sales",      "SalesOrderDetail"):     "SalesOrderDetail",
    ("Sales",      "SalesTerritory"):       "SalesTerritory",
    ("Sales",      "Customer"):             "Customer",
    ("Person",     "Person"):               "Person",
    ("Person",     "Address"):              "Address",
    ("Person",     "StateProvince"):        "StateProvince",
    ("Production", "Product"):              "Product",
    ("Production", "ProductSubcategory"):   "ProductSubcategory",
}

TARGET_SCHEMA = "bronze"
BATCH_ID      = str(uuid.uuid4())
LOAD_TS       = datetime.now(timezone.utc)
SOURCE_SYSTEM = "AdventureWorks2022"

# ─── Helpers ──────────────────────────────────────────────────────────────────

def ensure_schema(engine, schema: str) -> None:
    """Create the target schema if it doesn't exist."""
    with engine.begin() as conn:
        conn.execute(
            text(f"IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = :s) "
                 f"EXEC('CREATE SCHEMA [{schema}]')")
            .bindparams(s=schema)
        )
    logger.info("Schema [%s] ready.", schema)


def add_metadata(df: pd.DataFrame) -> pd.DataFrame:
    """Append standard Bronze metadata columns to a DataFrame."""
    df = df.copy()
    df["_source_system"]    = SOURCE_SYSTEM
    df["_load_timestamp"]   = LOAD_TS
    df["_batch_id"]         = BATCH_ID
    return df


def load_table(
    src_engine,
    tgt_engine,
    src_schema: str,
    src_table: str,
    tgt_table: str,
) -> int:
    """
    Full-refresh load of a single table into Bronze.
    Returns the number of rows written.
    """
    fqn_src = f"[{src_schema}].[{src_table}]"
    fqn_tgt = f"[{TARGET_SCHEMA}].[{tgt_table}]"
    logger.info("Loading %s → %s ...", fqn_src, fqn_tgt)

    # Extract
    df = pd.read_sql(f"SELECT * FROM {fqn_src}", src_engine)
    df = add_metadata(df)

    # Truncate target (full refresh)
    with tgt_engine.begin() as conn:
        conn.execute(text(f"IF OBJECT_ID('{fqn_tgt}', 'U') IS NOT NULL TRUNCATE TABLE {fqn_tgt}"))

    # Load
    df.to_sql(
        name=tgt_table,
        schema=TARGET_SCHEMA,
        con=tgt_engine,
        if_exists="append",   # table may not exist on first run → pandas creates it
        index=False,
        chunksize=5_000,
        method="multi",
    )

    row_count = len(df)
    logger.info("  ✓ %d rows loaded into %s", row_count, fqn_tgt)
    return row_count


# ─── Main ─────────────────────────────────────────────────────────────────────

def main() -> None:
    logger.info("=== Bronze Load Started  |  batch_id=%s ===", BATCH_ID)

    src_engine = create_engine(SOURCE_CONN, fast_executemany=True)
    tgt_engine = create_engine(TARGET_CONN, fast_executemany=True)

    ensure_schema(tgt_engine, TARGET_SCHEMA)

    total_rows = 0
    results: list[dict] = []

    for (src_schema, src_table), tgt_table in TABLES.items():
        try:
            n = load_table(src_engine, tgt_engine, src_schema, src_table, tgt_table)
            total_rows += n
            results.append({"table": tgt_table, "rows": n, "status": "SUCCESS"})
        except Exception as exc:
            logger.error("FAILED loading %s.%s: %s", src_schema, src_table, exc, exc_info=True)
            results.append({"table": tgt_table, "rows": 0, "status": f"FAILED: {exc}"})

    # Summary
    summary = pd.DataFrame(results)
    logger.info("\n=== Bronze Load Summary ===\n%s", summary.to_string(index=False))
    logger.info("Total rows loaded: %d", total_rows)
    logger.info("=== Bronze Load Finished ===")


if __name__ == "__main__":
    main()
