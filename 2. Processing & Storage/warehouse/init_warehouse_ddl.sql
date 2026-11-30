-- ==============================================================================
-- CampusFlow — Layer 2: Processing & Storage
-- Warehouse DDL Initialization Script (PostgreSQL warehouse_db)
-- Phase 2.5: Analytical Warehouse & Star Schema DDL
-- Compatible with Data Dictionary & Schemas (01-DATA-DICTIONARY-AND-SCHEMAS.md)
-- ==============================================================================

-- ------------------------------------------------------------------------------
-- 1. Schema Definitions
-- ------------------------------------------------------------------------------
CREATE SCHEMA IF NOT EXISTS staging;
CREATE SCHEMA IF NOT EXISTS gold;

-- Grant access on schemas to warehouse_user
GRANT ALL ON SCHEMA staging TO warehouse_user;
GRANT ALL ON SCHEMA gold TO warehouse_user;

-- ------------------------------------------------------------------------------
-- 2. Staging Layer: Canonical Silver Ingestion Landing Table
-- ------------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS staging.stg_canteen_transactions (
    transaction_id VARCHAR(50) PRIMARY KEY,
    timestamp TIMESTAMP NOT NULL,
    student_id VARCHAR(50) NOT NULL,
    student_name VARCHAR(100) NOT NULL,
    campus_major VARCHAR(100) NOT NULL,
    canteen_stall_id VARCHAR(50) NOT NULL,
    canteen_stall_name VARCHAR(100) NOT NULL,
    item_name VARCHAR(100) NOT NULL,
    item_category VARCHAR(30) NOT NULL,
    quantity INT NOT NULL,
    unit_price NUMERIC(12, 2) NOT NULL,
    total_amount NUMERIC(12, 2) NOT NULL,
    payment_method VARCHAR(30) NOT NULL,
    payment_status VARCHAR(20) NOT NULL,
    source_channel VARCHAR(30) NOT NULL,
    _ingested_at TIMESTAMP,
    _source_channel VARCHAR(30),
    _raw_source_file VARCHAR(255),
    _batch_id VARCHAR(100),
    _pipeline_batch_id VARCHAR(100),
    transaction_date DATE
);

-- ------------------------------------------------------------------------------
-- 3. Gold Layer: Dimensions
-- ------------------------------------------------------------------------------

-- Dimension 1: Students
CREATE TABLE IF NOT EXISTS gold.dim_students (
    student_key SERIAL PRIMARY KEY,
    student_id VARCHAR(50) UNIQUE NOT NULL,
    student_name VARCHAR(100) NOT NULL,
    campus_major VARCHAR(100) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Dimension 2: Canteen Stalls
CREATE TABLE IF NOT EXISTS gold.dim_canteen_stalls (
    stall_key SERIAL PRIMARY KEY,
    canteen_stall_id VARCHAR(50) UNIQUE NOT NULL,
    canteen_stall_name VARCHAR(100) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Dimension 3: Payment Methods
CREATE TABLE IF NOT EXISTS gold.dim_payment_methods (
    payment_method_key SERIAL PRIMARY KEY,
    payment_method_code VARCHAR(30) UNIQUE NOT NULL,
    payment_method_name VARCHAR(50) NOT NULL
);

-- Dimension 4: Date
CREATE TABLE IF NOT EXISTS gold.dim_date (
    date_key INT PRIMARY KEY, -- format YYYYMMDD, e.g. 20261121
    full_date DATE NOT NULL,
    day_of_week INT NOT NULL,
    day_name VARCHAR(20) NOT NULL,
    month INT NOT NULL,
    month_name VARCHAR(20) NOT NULL,
    year INT NOT NULL,
    is_weekend BOOLEAN NOT NULL
);

-- ------------------------------------------------------------------------------
-- 4. Gold Layer: Fact Table
-- ------------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS gold.fct_canteen_transactions (
    transaction_key BIGSERIAL PRIMARY KEY,
    transaction_id VARCHAR(50) UNIQUE NOT NULL,
    date_key INT REFERENCES gold.dim_date(date_key),
    student_key INT REFERENCES gold.dim_students(student_key),
    stall_key INT REFERENCES gold.dim_canteen_stalls(stall_key),
    payment_method_key INT REFERENCES gold.dim_payment_methods(payment_method_key),
    item_name VARCHAR(100) NOT NULL,
    item_category VARCHAR(30) NOT NULL,
    quantity INT NOT NULL,
    unit_price NUMERIC(12, 2) NOT NULL,
    total_amount NUMERIC(12, 2) NOT NULL,
    payment_status VARCHAR(20) NOT NULL,
    source_channel VARCHAR(30) NOT NULL,
    transaction_timestamp TIMESTAMP NOT NULL
);

-- ------------------------------------------------------------------------------
-- 5. Gold Layer: Aggregate Table
-- ------------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS gold.agg_daily_stall_revenue (
    date_key INT REFERENCES gold.dim_date(date_key),
    stall_key INT REFERENCES gold.dim_canteen_stalls(stall_key),
    total_orders INT NOT NULL,
    total_items_sold INT NOT NULL,
    gross_revenue NUMERIC(15, 2) NOT NULL,
    successful_revenue NUMERIC(15, 2) NOT NULL,
    PRIMARY KEY (date_key, stall_key)
);

-- Grant privileges on all tables & sequences to warehouse_user
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA staging TO warehouse_user;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA gold TO warehouse_user;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA gold TO warehouse_user;
