-- =============================================================================
-- Gold Layer DDL: Star Schema for AdventureWorks Data Warehouse
-- =============================================================================
-- Schemas   : gold
-- Tables    : dim_customer, dim_product, dim_date, dim_territory, fact_sales
-- Strategy  : Surrogate keys (IDENTITY), natural keys retained for lineage
-- =============================================================================

-- ----------------------------------------------------------------------------
-- 0. Schema
-- ----------------------------------------------------------------------------
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = 'gold')
    EXEC('CREATE SCHEMA [gold]');
GO

-- ============================================================================
-- 1. DIMENSION: dim_date
-- ============================================================================
IF OBJECT_ID('[gold].[dim_date]', 'U') IS NOT NULL DROP TABLE [gold].[dim_date];
GO

CREATE TABLE [gold].[dim_date] (
    date_key            INT             NOT NULL,   -- YYYYMMDD (natural PK, no IDENTITY)
    full_date           DATE            NOT NULL,
    [year]              SMALLINT        NOT NULL,
    quarter             TINYINT         NOT NULL,
    [month]             TINYINT         NOT NULL,
    month_name          NVARCHAR(10)    NOT NULL,
    month_short         NVARCHAR(3)     NOT NULL,
    week_of_year        TINYINT         NOT NULL,
    day_of_year         SMALLINT        NOT NULL,
    day_of_month        TINYINT         NOT NULL,
    day_of_week         TINYINT         NOT NULL,   -- 1=Mon … 7=Sun
    day_name            NVARCHAR(10)    NOT NULL,
    day_short           NVARCHAR(3)     NOT NULL,
    is_weekend          BIT             NOT NULL DEFAULT 0,
    is_weekday          BIT             NOT NULL DEFAULT 1,
    year_month          NCHAR(7)        NOT NULL,   -- YYYY-MM
    year_quarter        NVARCHAR(8)     NOT NULL,   -- YYYY-Qn
    fiscal_year         SMALLINT        NOT NULL,
    fiscal_quarter      TINYINT         NOT NULL,
    fiscal_year_label   NVARCHAR(8)     NOT NULL,   -- FYnnnn
    CONSTRAINT PK_dim_date PRIMARY KEY CLUSTERED (date_key)
);
GO

-- ============================================================================
-- 2. DIMENSION: dim_territory
-- ============================================================================
IF OBJECT_ID('[gold].[dim_territory]', 'U') IS NOT NULL DROP TABLE [gold].[dim_territory];
GO

CREATE TABLE [gold].[dim_territory] (
    territory_sk        INT             NOT NULL IDENTITY(1,1),
    territory_id        INT             NOT NULL,   -- natural key from source
    territory_name      NVARCHAR(50)    NOT NULL,
    country_region_code NVARCHAR(3)     NOT NULL,
    territory_group     NVARCHAR(50)    NOT NULL,
    _silver_load_ts     DATETIME2       NULL,
    CONSTRAINT PK_dim_territory PRIMARY KEY CLUSTERED (territory_sk),
    CONSTRAINT UQ_dim_territory_id UNIQUE (territory_id)
);
GO

-- ============================================================================
-- 3. DIMENSION: dim_customer
-- ============================================================================
IF OBJECT_ID('[gold].[dim_customer]', 'U') IS NOT NULL DROP TABLE [gold].[dim_customer];
GO

CREATE TABLE [gold].[dim_customer] (
    customer_sk         INT             NOT NULL IDENTITY(1,1),
    customer_id         INT             NOT NULL,   -- natural key
    account_number      NVARCHAR(20)    NULL,
    first_name          NVARCHAR(50)    NULL,
    middle_name         NVARCHAR(50)    NULL,
    last_name           NVARCHAR(50)    NULL,
    full_name           NVARCHAR(150)   NULL,
    person_type         NCHAR(2)        NULL,
    email_promotion     TINYINT         NULL,
    city                NVARCHAR(30)    NULL,
    state_province_name NVARCHAR(50)    NULL,
    state_province_code NVARCHAR(3)     NULL,
    country_region_code NVARCHAR(3)     NULL,
    postal_code         NVARCHAR(15)    NULL,
    territory_id        INT             NULL,
    _silver_load_ts     DATETIME2       NULL,
    CONSTRAINT PK_dim_customer PRIMARY KEY CLUSTERED (customer_sk),
    CONSTRAINT UQ_dim_customer_id UNIQUE (customer_id)
);
GO

-- ============================================================================
-- 4. DIMENSION: dim_product
-- ============================================================================
IF OBJECT_ID('[gold].[dim_product]', 'U') IS NOT NULL DROP TABLE [gold].[dim_product];
GO

CREATE TABLE [gold].[dim_product] (
    product_sk          INT             NOT NULL IDENTITY(1,1),
    product_id          INT             NOT NULL,   -- natural key
    product_name        NVARCHAR(50)    NOT NULL,
    product_number      NVARCHAR(25)    NULL,
    color               NVARCHAR(15)    NULL,
    standard_cost       DECIMAL(19, 4)  NULL,
    list_price          DECIMAL(19, 4)  NULL,
    size                NVARCHAR(5)     NULL,
    weight              DECIMAL(8, 2)   NULL,
    product_line        NCHAR(2)        NULL,
    product_class       NCHAR(2)        NULL,
    product_style       NCHAR(2)        NULL,
    subcategory_id      INT             NULL,
    subcategory_name    NVARCHAR(50)    NULL,
    category_id         INT             NULL,
    sell_start_date     DATE            NULL,
    sell_end_date       DATE            NULL,
    discontinued_date   DATE            NULL,
    is_active           AS (CAST(CASE WHEN discontinued_date IS NULL THEN 1 ELSE 0 END AS BIT)) PERSISTED,
    _silver_load_ts     DATETIME2       NULL,
    CONSTRAINT PK_dim_product PRIMARY KEY CLUSTERED (product_sk),
    CONSTRAINT UQ_dim_product_id UNIQUE (product_id)
);
GO

-- ============================================================================
-- 5. FACT: fact_sales
-- ============================================================================
IF OBJECT_ID('[gold].[fact_sales]', 'U') IS NOT NULL DROP TABLE [gold].[fact_sales];
GO

CREATE TABLE [gold].[fact_sales] (
    sales_fact_sk           BIGINT          NOT NULL IDENTITY(1,1),
    -- Natural keys (for debugging / lineage)
    sales_order_id          INT             NOT NULL,
    sales_order_detail_id   INT             NOT NULL,
    -- Surrogate key references
    customer_sk             INT             NOT NULL,
    product_sk              INT             NOT NULL,
    territory_sk            INT             NOT NULL,
    order_date_key          INT             NOT NULL,   -- FK → dim_date.date_key
    ship_date_key           INT             NULL,
    due_date_key            INT             NULL,
    -- Degenerate dimensions
    sales_order_number      NVARCHAR(25)    NOT NULL,
    is_online_order         BIT             NOT NULL DEFAULT 0,
    order_status            NVARCHAR(20)    NULL,
    -- Measures
    order_qty               SMALLINT        NOT NULL,
    unit_price              DECIMAL(19, 4)  NOT NULL,
    unit_price_discount     DECIMAL(5, 4)   NOT NULL DEFAULT 0,
    standard_cost           DECIMAL(19, 4)  NULL,
    list_price              DECIMAL(19, 4)  NULL,
    line_total              DECIMAL(38, 6)  NOT NULL,
    revenue                 DECIMAL(19, 4)  NOT NULL,
    gross_profit            AS (CAST(revenue - ISNULL(standard_cost, 0) * order_qty AS DECIMAL(19,4))) PERSISTED,
    freight                 DECIMAL(19, 4)  NULL,
    tax_amount              DECIMAL(19, 4)  NULL,
    total_due               DECIMAL(19, 4)  NULL,
    _silver_load_ts         DATETIME2       NULL,
    CONSTRAINT PK_fact_sales PRIMARY KEY CLUSTERED (sales_fact_sk),
    -- Foreign Keys
    CONSTRAINT FK_fact_sales_customer
        FOREIGN KEY (customer_sk)   REFERENCES [gold].[dim_customer] (customer_sk),
    CONSTRAINT FK_fact_sales_product
        FOREIGN KEY (product_sk)    REFERENCES [gold].[dim_product]  (product_sk),
    CONSTRAINT FK_fact_sales_territory
        FOREIGN KEY (territory_sk)  REFERENCES [gold].[dim_territory](territory_sk),
    CONSTRAINT FK_fact_sales_order_date
        FOREIGN KEY (order_date_key) REFERENCES [gold].[dim_date]    (date_key),
    CONSTRAINT FK_fact_sales_ship_date
        FOREIGN KEY (ship_date_key)  REFERENCES [gold].[dim_date]    (date_key),
    CONSTRAINT FK_fact_sales_due_date
        FOREIGN KEY (due_date_key)   REFERENCES [gold].[dim_date]    (date_key)
);
GO

-- ============================================================================
-- 6. Non-Clustered Indexes for query performance
-- ============================================================================
CREATE NONCLUSTERED INDEX IX_fact_sales_order_date
    ON [gold].[fact_sales] (order_date_key) INCLUDE (customer_sk, product_sk, revenue);

CREATE NONCLUSTERED INDEX IX_fact_sales_customer
    ON [gold].[fact_sales] (customer_sk) INCLUDE (order_date_key, revenue);

CREATE NONCLUSTERED INDEX IX_fact_sales_product
    ON [gold].[fact_sales] (product_sk) INCLUDE (order_date_key, revenue, order_qty);

CREATE NONCLUSTERED INDEX IX_fact_sales_territory
    ON [gold].[fact_sales] (territory_sk) INCLUDE (order_date_key, revenue);
GO

PRINT 'Gold schema DDL created successfully.';
GO
