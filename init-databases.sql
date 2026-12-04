-- ==============================================================================
-- CampusFlow PostgreSQL Multi-Database Initialization Script
-- Target: dpw-p14-campusflow (PostgreSQL 16)
-- Automatically executed on fresh container initialization via /docker-entrypoint-initdb.d
-- ==============================================================================

-- 1. Airflow Orchestration Database & Role
CREATE USER airflow_user WITH ENCRYPTED PASSWORD 'rQ5vN8mX2wK9tL4yP7zB1cV6nH3sF0jT';
CREATE DATABASE airflow_db OWNER airflow_user;
GRANT ALL PRIVILEGES ON DATABASE airflow_db TO airflow_user;

-- 2. Gitea Version Control Database & Role
CREATE USER gitea_user WITH ENCRYPTED PASSWORD 'gitea_secret123';
CREATE DATABASE gitea_db OWNER gitea_user;
GRANT ALL PRIVILEGES ON DATABASE gitea_db TO gitea_user;

-- 3. Data Warehouse Analytics Database & Role
CREATE USER warehouse_user WITH ENCRYPTED PASSWORD 'warehouse_secret123';
CREATE DATABASE warehouse_db OWNER warehouse_user;
GRANT ALL PRIVILEGES ON DATABASE warehouse_db TO warehouse_user;

-- 4. Isolated Experiment Data Warehouse Database (UAS Full-Stack Mode)
CREATE DATABASE warehouse_exp_db OWNER warehouse_user;
GRANT ALL PRIVILEGES ON DATABASE warehouse_exp_db TO warehouse_user;

-- Grant schema privileges in target databases
\c airflow_db
GRANT ALL ON SCHEMA public TO airflow_user;

\c gitea_db
GRANT ALL ON SCHEMA public TO gitea_user;

\c warehouse_db
GRANT ALL ON SCHEMA public TO warehouse_user;

\c warehouse_exp_db
GRANT ALL ON SCHEMA public TO warehouse_user;
