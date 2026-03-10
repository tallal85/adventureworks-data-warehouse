-- =============================================================================
-- Gold Layer Load: Populate Star Schema from Silver
-- =============================================================================
-- Execution order:
--   1. dim_date        (no FK dependencies)
--   2. dim_territory   (no FK dependencies)
--   3. dim_customer    (depends on silver.customer + silver.person + silver.address)
--   4. dim_product     (depends on silver.product + silver.product_subcategory)
--   5. fact_sales      (depends on all dims)
-- Strategy: TRUNCATE + INSERT (full refresh)
-- =============================================================================

SET NOCOUNT ON;
SET XACT_ABORT ON;
GO

-- ============================================================================
-- 1. dim_date  (no FK dependencies — load first)
-- ============================================================================
PRINT 'Loading dim_date...';

TRUNCATE TABLE [gold].[dim_date];

INSERT INTO [gold].[dim_date] (
    date_key, full_date, [year], quarter, [month], month_name, month_short,
    week_of_year, day_of_year, day_of_month, day_of_week, day_name, day_short,
    is_weekend, is_weekday, year_month, year_quarter,
    fiscal_year, fiscal_quarter, fiscal_year_label
)
SELECT
    CAST(FORMAT(full_date, 'yyyyMMdd') AS INT)  AS date_key,
    CAST(full_date AS DATE),
    CAST([year]         AS SMALLINT),
    CAST(quarter        AS TINYINT),
    CAST([month]        AS TINYINT),
    month_name,
    month_short,
    CAST(week_of_year   AS TINYINT),
    CAST(day_of_year    AS SMALLINT),
    CAST(day_of_month   AS TINYINT),
    CAST(day_of_week    AS TINYINT),
    day_name,
    day_short,
    CAST(is_weekend     AS BIT),
    CAST(is_weekday     AS BIT),
    year_month,
    year_quarter,
    CAST(fiscal_year    AS SMALLINT),
    CAST(fiscal_quarter AS TINYINT),
    fiscal_year_label
FROM [silver].[date_dimension];

PRINT CONCAT('  dim_date rows: ', @@ROWCOUNT);
GO

-- ============================================================================
-- 2. dim_territory
-- ============================================================================
PRINT 'Loading dim_territory...';

TRUNCATE TABLE [gold].[dim_territory];
DBCC CHECKIDENT ('[gold].[dim_territory]', RESEED, 0) WITH NO_INFOMSGS;

INSERT INTO [gold].[dim_territory] (
    territory_id, territory_name, country_region_code, territory_group, _silver_load_ts
)
SELECT
    territory_id,
    territory_name,
    country_region_code,
    territory_group,
    _silver_load_ts
FROM [silver].[sales_territory];

PRINT CONCAT('  dim_territory rows: ', @@ROWCOUNT);
GO

-- ============================================================================
-- 3. dim_customer  (person + address + state_province joined)
-- ============================================================================
PRINT 'Loading dim_customer...';

TRUNCATE TABLE [gold].[dim_customer];
DBCC CHECKIDENT ('[gold].[dim_customer]', RESEED, 0) WITH NO_INFOMSGS;

INSERT INTO [gold].[dim_customer] (
    customer_id, account_number,
    first_name, middle_name, last_name, full_name,
    person_type, email_promotion,
    city, state_province_name, state_province_code,
    country_region_code, postal_code,
    territory_id, _silver_load_ts
)
SELECT
    c.customer_id,
    c.account_number,
    p.first_name,
    p.middle_name,
    p.last_name,
    p.full_name,
    p.person_type,
    p.email_promotion,
    a.city,
    sp.state_province_name,
    sp.state_province_code,
    sp.country_region_code,
    a.postal_code,
    c.territory_id,
    c._silver_load_ts
FROM       [silver].[customer]       c
LEFT JOIN  [silver].[person]         p  ON c.person_id         = p.person_id
LEFT JOIN  [silver].[address]        a  ON c.customer_id       = a.address_id   -- simplified join; adjust if CA table present
LEFT JOIN  [silver].[state_province] sp ON a.state_province_id = sp.state_province_id;

PRINT CONCAT('  dim_customer rows: ', @@ROWCOUNT);
GO

-- ============================================================================
-- 4. dim_product  (product + subcategory)
-- ============================================================================
PRINT 'Loading dim_product...';

TRUNCATE TABLE [gold].[dim_product];
DBCC CHECKIDENT ('[gold].[dim_product]', RESEED, 0) WITH NO_INFOMSGS;

INSERT INTO [gold].[dim_product] (
    product_id, product_name, product_number,
    color, standard_cost, list_price,
    size, weight, product_line, product_class, product_style,
    subcategory_id, subcategory_name, category_id,
    sell_start_date, sell_end_date, discontinued_date,
    _silver_load_ts
)
SELECT
    pr.product_id,
    pr.product_name,
    pr.product_number,
    pr.color,
    pr.standard_cost,
    pr.list_price,
    pr.size,
    pr.weight,
    pr.product_line,
    pr.product_class,
    pr.product_style,
    pr.subcategory_id,
    sc.subcategory_name,
    sc.category_id,
    pr.sell_start_date,
    pr.sell_end_date,
    pr.discontinued_date,
    pr._silver_load_ts
FROM      [silver].[product]             pr
LEFT JOIN [silver].[product_subcategory] sc ON pr.subcategory_id = sc.subcategory_id;

PRINT CONCAT('  dim_product rows: ', @@ROWCOUNT);
GO

-- ============================================================================
-- 5. fact_sales  (surrogate key lookups from dims)
-- ============================================================================
PRINT 'Loading fact_sales...';

TRUNCATE TABLE [gold].[fact_sales];
DBCC CHECKIDENT ('[gold].[fact_sales]', RESEED, 0) WITH NO_INFOMSGS;

INSERT INTO [gold].[fact_sales] (
    sales_order_id, sales_order_detail_id,
    customer_sk, product_sk, territory_sk,
    order_date_key, ship_date_key, due_date_key,
    sales_order_number, is_online_order, order_status,
    order_qty, unit_price, unit_price_discount,
    standard_cost, list_price,
    line_total, revenue, freight, tax_amount, total_due,
    _silver_load_ts
)
SELECT
    -- Natural keys
    d.sales_order_id,
    d.sales_order_detail_id,
    -- Surrogate key lookups (ISNULL → -1 sentinel row for unknowns)
    ISNULL(dc.customer_sk,   -1)                                AS customer_sk,
    ISNULL(dp.product_sk,    -1)                                AS product_sk,
    ISNULL(dt.territory_sk,  -1)                                AS territory_sk,
    -- Date surrogate keys (YYYYMMDD integer lookup)
    ISNULL(
        CAST(FORMAT(h.order_date, 'yyyyMMdd') AS INT), 19000101) AS order_date_key,
    CAST(FORMAT(h.ship_date, 'yyyyMMdd') AS INT)                AS ship_date_key,
    CAST(FORMAT(h.due_date,  'yyyyMMdd') AS INT)                AS due_date_key,
    -- Degenerate dims
    h.sales_order_number,
    h.is_online_order,
    h.order_status,
    -- Measures
    d.order_qty,
    d.unit_price,
    d.unit_price_discount,
    dp.standard_cost,
    dp.list_price,
    d.line_total,
    d.revenue,
    h.freight,
    h.tax_amount,
    h.total_due,
    d._silver_load_ts
FROM      [silver].[sales_order_detail]  d
JOIN      [silver].[sales_order_header]  h  ON d.sales_order_id = h.sales_order_id
LEFT JOIN [gold].[dim_customer]         dc  ON h.customer_id    = dc.customer_id
LEFT JOIN [gold].[dim_product]          dp  ON d.product_id     = dp.product_id
LEFT JOIN [gold].[dim_territory]        dt  ON h.territory_id   = dt.territory_id;

PRINT CONCAT('  fact_sales rows: ', @@ROWCOUNT);
GO

PRINT '=== Gold Load Complete ===';
GO
