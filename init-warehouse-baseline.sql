-- ==============================================================================
-- CampusFlow Official Baseline Seed: warehouse_db (238 rows) & warehouse_exp_db
-- Source: backup/pre_migration_20261124/warehouse_db.sql + init_warehouse_ddl.sql
-- Executed automatically after init-databases.sql on fresh PostgreSQL volume,
-- or manually via:
--   Get-Content -Raw "init-warehouse-baseline.sql" | docker compose exec -T postgres psql -U postgres
-- ==============================================================================

-- Ensure warehouse_exp_db exists when executed standalone against an existing volume
SELECT 'CREATE DATABASE warehouse_exp_db OWNER warehouse_user'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'warehouse_exp_db')\gexec
GRANT ALL PRIVILEGES ON DATABASE warehouse_exp_db TO warehouse_user;

-- Ensure warehouse_db exists when executed standalone
SELECT 'CREATE DATABASE warehouse_db OWNER warehouse_user'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'warehouse_db')\gexec
GRANT ALL PRIVILEGES ON DATABASE warehouse_db TO warehouse_user;

\connect warehouse_db
--
-- PostgreSQL database dump
--


-- Dumped from database version 16.16
-- Dumped by pg_dump version 16.16

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- Name: warehouse_db; Type: DATABASE; Schema: -; Owner: warehouse_user
--





SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- Name: gold; Type: SCHEMA; Schema: -; Owner: warehouse_user
--

CREATE SCHEMA IF NOT EXISTS gold;


ALTER SCHEMA gold OWNER TO warehouse_user;

--
-- Name: staging; Type: SCHEMA; Schema: -; Owner: warehouse_user
--

CREATE SCHEMA IF NOT EXISTS staging;


ALTER SCHEMA staging OWNER TO warehouse_user;

SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: agg_daily_stall_revenue; Type: TABLE; Schema: gold; Owner: warehouse_user
--

CREATE TABLE gold.agg_daily_stall_revenue (
    date_key integer NOT NULL,
    stall_key integer NOT NULL,
    total_orders integer NOT NULL,
    total_items_sold integer NOT NULL,
    gross_revenue numeric(15,2) NOT NULL,
    successful_revenue numeric(15,2) NOT NULL
);


ALTER TABLE gold.agg_daily_stall_revenue OWNER TO warehouse_user;

--
-- Name: dim_canteen_stalls; Type: TABLE; Schema: gold; Owner: warehouse_user
--

CREATE TABLE gold.dim_canteen_stalls (
    stall_key integer NOT NULL,
    canteen_stall_id character varying(50) NOT NULL,
    canteen_stall_name character varying(100) NOT NULL,
    created_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP
);


ALTER TABLE gold.dim_canteen_stalls OWNER TO warehouse_user;

--
-- Name: dim_canteen_stalls_stall_key_seq; Type: SEQUENCE; Schema: gold; Owner: warehouse_user
--

CREATE SEQUENCE gold.dim_canteen_stalls_stall_key_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE gold.dim_canteen_stalls_stall_key_seq OWNER TO warehouse_user;

--
-- Name: dim_canteen_stalls_stall_key_seq; Type: SEQUENCE OWNED BY; Schema: gold; Owner: warehouse_user
--

ALTER SEQUENCE gold.dim_canteen_stalls_stall_key_seq OWNED BY gold.dim_canteen_stalls.stall_key;


--
-- Name: dim_date; Type: TABLE; Schema: gold; Owner: warehouse_user
--

CREATE TABLE gold.dim_date (
    date_key integer NOT NULL,
    full_date date NOT NULL,
    day_of_week integer NOT NULL,
    month integer NOT NULL,
    year integer NOT NULL,
    is_weekend boolean NOT NULL,
    day_name character varying(256),
    month_name character varying(256)
);


ALTER TABLE gold.dim_date OWNER TO warehouse_user;

--
-- Name: dim_payment_methods; Type: TABLE; Schema: gold; Owner: warehouse_user
--

CREATE TABLE gold.dim_payment_methods (
    payment_method_key integer NOT NULL,
    payment_method_code character varying(30) NOT NULL,
    payment_method_name character varying(256)
);


ALTER TABLE gold.dim_payment_methods OWNER TO warehouse_user;

--
-- Name: dim_payment_methods_payment_method_key_seq; Type: SEQUENCE; Schema: gold; Owner: warehouse_user
--

CREATE SEQUENCE gold.dim_payment_methods_payment_method_key_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE gold.dim_payment_methods_payment_method_key_seq OWNER TO warehouse_user;

--
-- Name: dim_payment_methods_payment_method_key_seq; Type: SEQUENCE OWNED BY; Schema: gold; Owner: warehouse_user
--

ALTER SEQUENCE gold.dim_payment_methods_payment_method_key_seq OWNED BY gold.dim_payment_methods.payment_method_key;


--
-- Name: dim_students; Type: TABLE; Schema: gold; Owner: warehouse_user
--

CREATE TABLE gold.dim_students (
    student_key integer NOT NULL,
    student_id character varying(50) NOT NULL,
    student_name character varying(100) NOT NULL,
    campus_major character varying(100) NOT NULL,
    created_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP,
    updated_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP
);


ALTER TABLE gold.dim_students OWNER TO warehouse_user;

--
-- Name: dim_students_student_key_seq; Type: SEQUENCE; Schema: gold; Owner: warehouse_user
--

CREATE SEQUENCE gold.dim_students_student_key_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE gold.dim_students_student_key_seq OWNER TO warehouse_user;

--
-- Name: dim_students_student_key_seq; Type: SEQUENCE OWNED BY; Schema: gold; Owner: warehouse_user
--

ALTER SEQUENCE gold.dim_students_student_key_seq OWNED BY gold.dim_students.student_key;


--
-- Name: fct_canteen_transactions; Type: TABLE; Schema: gold; Owner: warehouse_user
--

CREATE TABLE gold.fct_canteen_transactions (
    transaction_key bigint NOT NULL,
    transaction_id character varying(50) NOT NULL,
    date_key integer,
    student_key integer,
    stall_key integer,
    payment_method_key integer,
    item_name character varying(100) NOT NULL,
    item_category character varying(30) NOT NULL,
    quantity integer NOT NULL,
    unit_price numeric(12,2) NOT NULL,
    total_amount numeric(12,2) NOT NULL,
    payment_status character varying(20) NOT NULL,
    source_channel character varying(30) NOT NULL,
    transaction_timestamp timestamp without time zone NOT NULL
);


ALTER TABLE gold.fct_canteen_transactions OWNER TO warehouse_user;

--
-- Name: fct_canteen_transactions_transaction_key_seq; Type: SEQUENCE; Schema: gold; Owner: warehouse_user
--

CREATE SEQUENCE gold.fct_canteen_transactions_transaction_key_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE gold.fct_canteen_transactions_transaction_key_seq OWNER TO warehouse_user;

--
-- Name: fct_canteen_transactions_transaction_key_seq; Type: SEQUENCE OWNED BY; Schema: gold; Owner: warehouse_user
--

ALTER SEQUENCE gold.fct_canteen_transactions_transaction_key_seq OWNED BY gold.fct_canteen_transactions.transaction_key;


--
-- Name: stg_canteen_transactions; Type: TABLE; Schema: staging; Owner: warehouse_user
--

CREATE TABLE staging.stg_canteen_transactions (
    transaction_id character varying(50) NOT NULL,
    "timestamp" timestamp without time zone NOT NULL,
    student_id character varying(50) NOT NULL,
    student_name character varying(100) NOT NULL,
    campus_major character varying(100) NOT NULL,
    canteen_stall_id character varying(50) NOT NULL,
    canteen_stall_name character varying(100) NOT NULL,
    item_name character varying(100) NOT NULL,
    item_category character varying(30) NOT NULL,
    quantity integer NOT NULL,
    unit_price numeric(12,2) NOT NULL,
    total_amount numeric(12,2) NOT NULL,
    payment_method character varying(30) NOT NULL,
    payment_status character varying(20) NOT NULL,
    source_channel character varying(30) NOT NULL,
    _ingested_at timestamp without time zone,
    _source_channel character varying(30),
    _raw_source_file character varying(255),
    _batch_id character varying(100),
    _pipeline_batch_id character varying(100),
    transaction_date date
);


ALTER TABLE staging.stg_canteen_transactions OWNER TO warehouse_user;

--
-- Name: stg_transactions; Type: VIEW; Schema: staging; Owner: warehouse_user
--

CREATE VIEW staging.stg_transactions AS
 WITH source AS (
         SELECT stg_canteen_transactions.transaction_id,
            stg_canteen_transactions."timestamp",
            stg_canteen_transactions.student_id,
            stg_canteen_transactions.student_name,
            stg_canteen_transactions.campus_major,
            stg_canteen_transactions.canteen_stall_id,
            stg_canteen_transactions.canteen_stall_name,
            stg_canteen_transactions.item_name,
            stg_canteen_transactions.item_category,
            stg_canteen_transactions.quantity,
            stg_canteen_transactions.unit_price,
            stg_canteen_transactions.total_amount,
            stg_canteen_transactions.payment_method,
            stg_canteen_transactions.payment_status,
            stg_canteen_transactions.source_channel,
            stg_canteen_transactions._ingested_at,
            stg_canteen_transactions._source_channel,
            stg_canteen_transactions._raw_source_file,
            stg_canteen_transactions._batch_id,
            stg_canteen_transactions._pipeline_batch_id,
            stg_canteen_transactions.transaction_date
           FROM staging.stg_canteen_transactions
        ), staged AS (
         SELECT source.transaction_id,
            source."timestamp" AS transaction_timestamp,
            date(source."timestamp") AS transaction_date,
            (to_char(source."timestamp", 'YYYYMMDD'::text))::integer AS date_key,
            source.student_id,
            source.student_name,
            source.campus_major,
            source.canteen_stall_id,
            source.canteen_stall_name,
            source.item_name,
            source.item_category,
            source.quantity,
            source.unit_price,
            source.total_amount,
            source.payment_method AS payment_method_code,
                CASE source.payment_method
                    WHEN 'QRIS'::text THEN 'QRIS Payment'::character varying
                    WHEN 'KTM_PAY'::text THEN 'KTM / Student Card RFID'::character varying
                    WHEN 'CASH'::text THEN 'Cash'::character varying
                    WHEN 'BANK_TRANSFER'::text THEN 'Bank Transfer'::character varying
                    ELSE source.payment_method
                END AS payment_method_name,
            source.payment_status,
            source.source_channel,
            source._ingested_at,
            source._batch_id
           FROM source
        )
 SELECT transaction_id,
    transaction_timestamp,
    transaction_date,
    date_key,
    student_id,
    student_name,
    campus_major,
    canteen_stall_id,
    canteen_stall_name,
    item_name,
    item_category,
    quantity,
    unit_price,
    total_amount,
    payment_method_code,
    payment_method_name,
    payment_status,
    source_channel,
    _ingested_at,
    _batch_id
   FROM staged;


ALTER VIEW staging.stg_transactions OWNER TO warehouse_user;

--
-- Name: dim_canteen_stalls stall_key; Type: DEFAULT; Schema: gold; Owner: warehouse_user
--

ALTER TABLE ONLY gold.dim_canteen_stalls ALTER COLUMN stall_key SET DEFAULT nextval('gold.dim_canteen_stalls_stall_key_seq'::regclass);


--
-- Name: dim_payment_methods payment_method_key; Type: DEFAULT; Schema: gold; Owner: warehouse_user
--

ALTER TABLE ONLY gold.dim_payment_methods ALTER COLUMN payment_method_key SET DEFAULT nextval('gold.dim_payment_methods_payment_method_key_seq'::regclass);


--
-- Name: dim_students student_key; Type: DEFAULT; Schema: gold; Owner: warehouse_user
--

ALTER TABLE ONLY gold.dim_students ALTER COLUMN student_key SET DEFAULT nextval('gold.dim_students_student_key_seq'::regclass);


--
-- Name: fct_canteen_transactions transaction_key; Type: DEFAULT; Schema: gold; Owner: warehouse_user
--

ALTER TABLE ONLY gold.fct_canteen_transactions ALTER COLUMN transaction_key SET DEFAULT nextval('gold.fct_canteen_transactions_transaction_key_seq'::regclass);


--
-- Data for Name: agg_daily_stall_revenue; Type: TABLE DATA; Schema: gold; Owner: warehouse_user
--

COPY gold.agg_daily_stall_revenue (date_key, stall_key, total_orders, total_items_sold, gross_revenue, successful_revenue) FROM stdin;
20261121	1	59	87	1019000.00	985000.00
20261121	2	48	68	844000.00	786000.00
20261121	3	48	71	823000.00	795000.00
20261121	4	42	67	804000.00	774000.00
20261121	5	41	66	668000.00	645000.00
\.


--
-- Data for Name: dim_canteen_stalls; Type: TABLE DATA; Schema: gold; Owner: warehouse_user
--

COPY gold.dim_canteen_stalls (stall_key, canteen_stall_id, canteen_stall_name, created_at) FROM stdin;
1	STALL-01	Kantin Barokah	2026-11-21 08:00:00
2	STALL-02	Warung Soto Lamongan	2026-11-21 08:15:00
3	STALL-03	Ayam Geprek Kampus	2026-11-21 08:35:00
4	STALL-04	Kedai Kopi Mahasiswa	2026-11-21 07:00:05
5	STALL-05	Dapur Mbak Sri	2026-11-21 07:01:59
\.


--
-- Data for Name: dim_date; Type: TABLE DATA; Schema: gold; Owner: warehouse_user
--

COPY gold.dim_date (date_key, full_date, day_of_week, month, year, is_weekend, day_name, month_name) FROM stdin;
20261121	2026-11-21	6	11	2026	t	Saturday	November
\.


--
-- Data for Name: dim_payment_methods; Type: TABLE DATA; Schema: gold; Owner: warehouse_user
--

COPY gold.dim_payment_methods (payment_method_key, payment_method_code, payment_method_name) FROM stdin;
1	CASH	Cash
3	QRIS	QRIS Payment
4	BANK_TRANSFER	Bank Transfer
2	KTM_PAY	KTM / Student Card RFID
\.


--
-- Data for Name: dim_students; Type: TABLE DATA; Schema: gold; Owner: warehouse_user
--

COPY gold.dim_students (student_key, student_id, student_name, campus_major, created_at, updated_at) FROM stdin;
1	STD-2024-001	Rizky Pratama	Sains Data Terapan	2026-11-21 08:00:00	2026-11-21 19:46:49
2	STD-2024-002	Ahmad Fauzan	Teknik Informatika	2026-11-21 08:15:00	2026-11-21 17:38:24
3	STD-2024-003	Nur Hidayah	Teknik Informatika	2026-11-21 08:35:00	2026-11-21 17:36:05
4	STD-2024-004	Siti Rahma	Sains Data Terapan	2026-11-21 09:00:00	2026-11-21 19:56:29
6	STD-2024-005	Budi Santoso	Teknik Elektro	2026-11-21 09:10:51	2026-11-21 18:12:38
5	STD-2024-006	Dewi Lestari	Teknik Telekomunikasi	2026-11-21 09:20:00	2026-11-21 17:11:39
7	STD-2024-007	Putri Maharani	Teknik Komputer	2026-11-21 07:00:05	2026-11-21 19:29:52
8	STD-2024-008	Fajar Nugraha	Teknik Elektro	2026-11-21 13:47:27	2026-11-21 19:18:54
25	STD-2024-009	Aditya Wijaya	Sains Data Terapan	2026-11-21 17:32:43	2026-11-21 17:32:43
9	STD-2024-010	Annisa Permata	Teknik Komputer	2026-11-21 07:38:35	2026-11-21 16:08:37
10	STD-2024-011	Dimas Saputra	Teknik Informatika	2026-11-21 07:20:55	2026-11-21 19:35:34
11	STD-2024-012	Intan Nuraini	Teknik Telekomunikasi	2026-11-21 11:29:23	2026-11-21 15:35:31
12	STD-2024-013	Farhan Maulana	Sains Data Terapan	2026-11-21 10:17:44	2026-11-21 19:48:14
13	STD-2024-014	Nabila Azzahra	Teknik Informatika	2026-11-21 07:07:31	2026-11-21 19:07:17
14	STD-2024-015	Reza Rahardian	Teknik Komputer	2026-11-21 12:42:37	2026-11-21 18:25:24
15	STD-2024-016	Maya Anggraini	Teknik Elektro	2026-11-21 10:15:43	2026-11-21 16:39:23
16	STD-2024-017	Yoga Pratama	Teknik Telekomunikasi	2026-11-21 07:09:31	2026-11-21 19:24:01
17	STD-2024-018	Tiara Andini	Sains Data Terapan	2026-11-21 07:01:59	2026-11-21 18:46:56
18	STD-2024-019	Gilang Ramadhan	Teknik Informatika	2026-11-21 08:48:52	2026-11-21 18:01:35
19	STD-2024-020	Fitri Handayani	Teknik Komputer	2026-11-21 17:23:52	2026-11-21 17:23:52
20	STD-2024-021	Kevin Sanjaya	Teknik Elektro	2026-11-21 07:15:17	2026-11-21 18:06:57
21	STD-2024-022	Clarissa Olivia	Sains Data Terapan	2026-11-21 07:00:35	2026-11-21 19:51:17
22	STD-2024-023	Hendra Kurniawan	Teknik Telekomunikasi	2026-11-21 10:22:23	2026-11-21 15:01:34
23	STD-2024-024	Alifia Zahra	Teknik Informatika	2026-11-21 07:56:52	2026-11-21 17:52:41
24	STD-2024-025	Ilham Pratama	Teknik Komputer	2026-11-21 16:31:37	2026-11-21 18:41:26
\.


--
-- Data for Name: fct_canteen_transactions; Type: TABLE DATA; Schema: gold; Owner: warehouse_user
--

COPY gold.fct_canteen_transactions (transaction_key, transaction_id, date_key, student_key, stall_key, payment_method_key, item_name, item_category, quantity, unit_price, total_amount, payment_status, source_channel, transaction_timestamp) FROM stdin;
45	TXN-20261121-EEGM6	20261121	20	1	3	Es Teh Manis	BEVERAGE	1	4000.00	4000.00	SUCCESS	KAFKA_STREAM	2026-11-21 10:07:44
125	TXN-20261121-42QUO	20261121	13	1	3	Nasi Rames Barokah	FOOD	1	15000.00	15000.00	SUCCESS	REST_API	2026-11-21 17:17:15
83	TXN-20261121-J3RH2	20261121	21	1	3	Nasi Rames Barokah	FOOD	4	15000.00	60000.00	SUCCESS	KAFKA_STREAM	2026-11-21 13:10:39
20	TXN-20261121-X2O6V	20261121	20	1	3	Nasi Rames Barokah	FOOD	2	15000.00	30000.00	SUCCESS	KAFKA_STREAM	2026-11-21 07:54:01
127	TXN-20261121-64YGT	20261121	19	1	3	Es Teh Manis	BEVERAGE	1	4000.00	4000.00	SUCCESS	REST_API	2026-11-21 17:23:52
106	TXN-20261121-EN1JP	20261121	11	1	3	Nasi Rames Barokah	FOOD	2	15000.00	30000.00	SUCCESS	REST_API	2026-11-21 15:35:31
11	TXN-20261121-2WHNQ	20261121	16	1	4	Nasi Kuning Komplit	FOOD	1	13000.00	13000.00	SUCCESS	KAFKA_STREAM	2026-11-21 07:09:31
44	TXN-20261121-VMNAV	20261121	20	1	3	Tempe Mendoan	SNACK	1	5000.00	5000.00	SUCCESS	KAFKA_STREAM	2026-11-21 10:00:30
128	TXN-20261121-TFVEP	20261121	23	1	3	Es Teh Manis	BEVERAGE	1	4000.00	4000.00	SUCCESS	REST_API	2026-11-21 17:52:41
51	TXN-20261121-6G7LN	20261121	22	1	3	Tempe Mendoan	SNACK	1	5000.00	5000.00	SUCCESS	REST_API	2026-11-21 10:22:23
28	TXN-20261121-BON4E	20261121	21	1	1	Nasi Kuning Komplit	FOOD	1	13000.00	13000.00	SUCCESS	KAFKA_STREAM	2026-11-21 08:25:58
101	TXN-20261121-2RC13	20261121	17	1	3	Nasi Kuning Komplit	FOOD	1	13000.00	13000.00	SUCCESS	KAFKA_STREAM	2026-11-21 15:02:25
99	TXN-20261121-MN2NO	20261121	20	1	2	Es Teh Manis	BEVERAGE	1	4000.00	4000.00	SUCCESS	KAFKA_STREAM	2026-11-21 14:56:04
18	TXN-20261121-9L33X	20261121	10	1	2	Es Teh Manis	BEVERAGE	1	4000.00	4000.00	SUCCESS	KAFKA_STREAM	2026-11-21 07:45:04
80	TXN-20261121-8G6Y0	20261121	16	1	1	Tempe Mendoan	SNACK	2	5000.00	10000.00	SUCCESS	KAFKA_STREAM	2026-11-21 13:02:21
49	TXN-20261121-AOOSK	20261121	12	1	3	Nasi Rames Barokah	FOOD	1	15000.00	15000.00	SUCCESS	REST_API	2026-11-21 10:17:44
50	TXN-20261121-15PKY	20261121	13	1	3	Nasi Rames Barokah	FOOD	3	15000.00	45000.00	SUCCESS	REST_API	2026-11-21 10:19:10
91	TXN-20261121-DQ6D2	20261121	10	1	3	Tempe Mendoan	SNACK	1	5000.00	5000.00	SUCCESS	KAFKA_STREAM	2026-11-21 13:59:45
10	TXN-20261121-FVWM5	20261121	21	1	3	Nasi Kuning Komplit	FOOD	1	13000.00	13000.00	SUCCESS	KAFKA_STREAM	2026-11-21 07:07:46
24	TXN-20261121-OI541	20261121	17	1	1	Tempe Mendoan	SNACK	1	5000.00	5000.00	SUCCESS	KAFKA_STREAM	2026-11-21 08:10:37
21	TXN-20261121-MZC3N	20261121	23	1	1	Tempe Mendoan	SNACK	1	5000.00	5000.00	SUCCESS	REST_API	2026-11-21 07:56:52
94	TXN-20261121-N0CXD	20261121	16	1	1	Nasi Rames Barokah	FOOD	1	15000.00	15000.00	SUCCESS	REST_API	2026-11-21 14:19:08
186	TXN-20261121-NIOET	20261121	10	5	3	Jus Alpukat	BEVERAGE	1	10000.00	10000.00	SUCCESS	CSV_BATCH	2026-11-21 17:13:31
187	TXN-20261121-7VL5K	20261121	13	4	1	Kopi Susu Gula Aren	BEVERAGE	1	12000.00	12000.00	SUCCESS	CSV_BATCH	2026-11-21 17:16:04
188	TXN-20261121-NL7QX	20261121	25	5	3	Jus Alpukat	BEVERAGE	2	10000.00	20000.00	SUCCESS	CSV_BATCH	2026-11-21 17:32:43
189	TXN-20261121-8I4ND	20261121	3	3	3	Ayam Geprek Sambal Korek	FOOD	2	15000.00	30000.00	SUCCESS	CSV_BATCH	2026-11-21 17:36:05
190	TXN-20261121-BZWOG	20261121	17	5	3	Mie Goreng Jawa	FOOD	1	15000.00	15000.00	SUCCESS	CSV_BATCH	2026-11-21 18:46:56
191	TXN-20261121-GB1LS	20261121	8	5	3	Pisang Coklat Crispy	SNACK	1	8000.00	8000.00	SUCCESS	CSV_BATCH	2026-11-21 18:52:40
192	TXN-20261121-JTM3B	20261121	13	3	1	Es Lemon Tea	BEVERAGE	1	6000.00	6000.00	SUCCESS	CSV_BATCH	2026-11-21 19:07:17
193	TXN-20261121-RJ2B6	20261121	8	1	3	Nasi Rames Barokah	FOOD	2	15000.00	30000.00	SUCCESS	CSV_BATCH	2026-11-21 19:18:54
98	TXN-20261121-YGFHS	20261121	2	3	2	Es Lemon Tea	BEVERAGE	1	6000.00	6000.00	SUCCESS	REST_API	2026-11-21 14:54:30
95	TXN-20261121-FIN3K	20261121	17	4	3	Kentang Goreng	SNACK	3	10000.00	30000.00	SUCCESS	KAFKA_STREAM	2026-11-21 14:48:28
26	TXN-20261121-UXX1C	20261121	10	3	3	Es Lemon Tea	BEVERAGE	1	6000.00	6000.00	PENDING	KAFKA_STREAM	2026-11-21 08:12:32
47	TXN-20261121-W4JIA	20261121	5	2	3	Es Jeruk Peras	BEVERAGE	1	5000.00	5000.00	SUCCESS	REST_API	2026-11-21 10:13:03
108	TXN-20261121-13X0B	20261121	17	2	3	Kerupuk Kaleng	SNACK	1	2000.00	2000.00	SUCCESS	REST_API	2026-11-21 15:52:53
116	TXN-20261121-99RMF	20261121	7	2	3	Kerupuk Kaleng	SNACK	2	2000.00	4000.00	SUCCESS	KAFKA_STREAM	2026-11-21 16:29:28
144	TXN-20261121-YCDXA	20261121	1	5	3	Jus Alpukat	BEVERAGE	2	10000.00	20000.00	SUCCESS	KAFKA_STREAM	2026-11-21 19:46:49
93	TXN-20261121-8BBM2	20261121	3	5	2	Air Mineral	BEVERAGE	1	3000.00	3000.00	SUCCESS	REST_API	2026-11-21 14:17:19
102	TXN-20261121-304LF	20261121	16	4	4	Kopi Susu Gula Aren	BEVERAGE	1	12000.00	12000.00	SUCCESS	KAFKA_STREAM	2026-11-21 15:26:38
111	TXN-20261121-1D9I6	20261121	6	1	1	Tempe Mendoan	SNACK	2	5000.00	10000.00	SUCCESS	REST_API	2026-11-21 15:56:41
143	TXN-20261121-R15OG	20261121	10	3	3	Ayam Geprek Sambal Korek	FOOD	1	15000.00	15000.00	SUCCESS	KAFKA_STREAM	2026-11-21 19:35:34
8	TXN-20261121-ENHGV	20261121	17	5	3	Nasi Goreng Spesial	FOOD	3	16000.00	48000.00	SUCCESS	KAFKA_STREAM	2026-11-21 07:01:59
16	TXN-20261121-A802T	20261121	10	3	2	Ayam Geprek Sambal Korek	FOOD	2	15000.00	30000.00	SUCCESS	KAFKA_STREAM	2026-11-21 07:28:54
109	TXN-20261121-67F32	20261121	1	5	3	Air Mineral	BEVERAGE	1	3000.00	3000.00	SUCCESS	KAFKA_STREAM	2026-11-21 15:55:55
120	TXN-20261121-GWZJA	20261121	10	3	3	Ayam Geprek Sambal Korek	FOOD	1	15000.00	15000.00	SUCCESS	KAFKA_STREAM	2026-11-21 17:04:06
73	TXN-20261121-KD262	20261121	14	4	3	Kentang Goreng	SNACK	3	10000.00	30000.00	SUCCESS	REST_API	2026-11-21 12:42:37
1	TXN-20261121-EXP01	20261121	1	1	3	Ayam Geprek Sambal Korek	FOOD	2	15000.00	30000.00	SUCCESS	REST_API	2026-11-21 08:00:00
14	TXN-20261121-GAES2	20261121	10	3	3	Ayam Geprek Keju Mozarella	FOOD	1	20000.00	20000.00	SUCCESS	KAFKA_STREAM	2026-11-21 07:20:55
123	TXN-20261121-5FW4V	20261121	10	4	2	Matcha Latte	BEVERAGE	2	15000.00	30000.00	SUCCESS	KAFKA_STREAM	2026-11-21 17:11:44
64	TXN-20261121-4XDPT	20261121	6	1	2	Nasi Kuning Komplit	FOOD	1	13000.00	13000.00	SUCCESS	REST_API	2026-11-21 11:35:45
60	TXN-20261121-YY231	20261121	21	4	2	Americano Ice	BEVERAGE	1	10000.00	10000.00	SUCCESS	KAFKA_STREAM	2026-11-21 11:28:34
134	TXN-20261121-8TDHS	20261121	17	3	3	Es Lemon Tea	BEVERAGE	2	6000.00	12000.00	SUCCESS	KAFKA_STREAM	2026-11-21 18:34:09
33	TXN-20261121-GF1FQ	20261121	17	3	3	Jamur Crispy	SNACK	1	8000.00	8000.00	SUCCESS	KAFKA_STREAM	2026-11-21 09:01:53
163	TXN-20261121-WOQTG	20261121	20	3	2	Jamur Crispy	SNACK	1	8000.00	8000.00	SUCCESS	CSV_BATCH	2026-11-21 11:15:39
118	TXN-20261121-DZW0K	20261121	1	3	3	Es Lemon Tea	BEVERAGE	2	6000.00	12000.00	SUCCESS	KAFKA_STREAM	2026-11-21 16:34:08
104	TXN-20261121-O1GAL	20261121	23	5	4	Air Mineral	BEVERAGE	2	3000.00	6000.00	SUCCESS	REST_API	2026-11-21 15:33:03
138	TXN-20261121-2HYNO	20261121	16	4	1	Americano Ice	BEVERAGE	2	10000.00	20000.00	SUCCESS	KAFKA_STREAM	2026-11-21 18:54:08
90	TXN-20261121-MRMG9	20261121	21	2	1	Kerupuk Kaleng	SNACK	1	2000.00	2000.00	SUCCESS	KAFKA_STREAM	2026-11-21 13:53:46
105	TXN-20261121-3M0IV	20261121	20	2	3	Kerupuk Kaleng	SNACK	1	2000.00	2000.00	SUCCESS	REST_API	2026-11-21 15:34:44
7	TXN-20261121-MJUJK	20261121	21	4	3	Kopi Susu Gula Aren	BEVERAGE	2	12000.00	24000.00	SUCCESS	KAFKA_STREAM	2026-11-21 07:00:35
63	TXN-20261121-1PJRL	20261121	20	3	3	Ayam Geprek Keju Mozarella	FOOD	1	20000.00	20000.00	SUCCESS	KAFKA_STREAM	2026-11-21 11:34:27
112	TXN-20261121-TEGB8	20261121	17	5	3	Pisang Coklat Crispy	SNACK	1	8000.00	8000.00	SUCCESS	KAFKA_STREAM	2026-11-21 15:59:58
57	TXN-20261121-Y8W92	20261121	10	2	2	Es Jeruk Peras	BEVERAGE	1	5000.00	5000.00	SUCCESS	KAFKA_STREAM	2026-11-21 11:20:29
54	TXN-20261121-F5TRA	20261121	17	2	3	Soto Daging Sapi	FOOD	1	22000.00	22000.00	SUCCESS	KAFKA_STREAM	2026-11-21 10:45:14
85	TXN-20261121-I413J	20261121	7	1	3	Nasi Rames Barokah	FOOD	1	15000.00	15000.00	SUCCESS	KAFKA_STREAM	2026-11-21 13:26:27
29	TXN-20261121-HYSYC	20261121	21	3	3	Ayam Geprek Keju Mozarella	FOOD	2	20000.00	40000.00	SUCCESS	KAFKA_STREAM	2026-11-21 08:25:58
32	TXN-20261121-EZ3A2	20261121	18	2	3	Soto Daging Sapi	FOOD	1	22000.00	22000.00	SUCCESS	REST_API	2026-11-21 08:48:52
140	TXN-20261121-ZHT15	20261121	10	4	3	Americano Ice	BEVERAGE	1	10000.00	10000.00	SUCCESS	KAFKA_STREAM	2026-11-21 19:26:22
34	TXN-20261121-KE72P	20261121	7	1	3	Tempe Mendoan	SNACK	1	5000.00	5000.00	SUCCESS	KAFKA_STREAM	2026-11-21 09:06:30
87	TXN-20261121-CIX8O	20261121	17	3	1	Ayam Geprek Sambal Korek	FOOD	2	15000.00	30000.00	SUCCESS	KAFKA_STREAM	2026-11-21 13:38:36
110	TXN-20261121-AN8HT	20261121	21	5	3	Nasi Goreng Spesial	FOOD	1	16000.00	16000.00	SUCCESS	KAFKA_STREAM	2026-11-21 15:56:13
96	TXN-20261121-GH0HF	20261121	8	2	2	Soto Ayam Komplit	FOOD	1	18000.00	18000.00	SUCCESS	REST_API	2026-11-21 14:49:29
25	TXN-20261121-MGANM	20261121	21	2	3	Es Jeruk Peras	BEVERAGE	2	5000.00	10000.00	SUCCESS	KAFKA_STREAM	2026-11-21 08:11:37
121	TXN-20261121-61DDE	20261121	17	2	1	Es Jeruk Peras	BEVERAGE	1	5000.00	5000.00	SUCCESS	KAFKA_STREAM	2026-11-21 17:09:00
72	TXN-20261121-CHZSC	20261121	7	4	3	Roti Bakar Coklat Keju	SNACK	1	12000.00	12000.00	SUCCESS	KAFKA_STREAM	2026-11-21 12:38:23
147	TXN-20261121-DB5PQ	20261121	4	2	1	Kerupuk Kaleng	SNACK	1	2000.00	2000.00	SUCCESS	REST_API	2026-11-21 19:56:29
58	TXN-20261121-09JFX	20261121	21	2	3	Kerupuk Kaleng	SNACK	1	2000.00	2000.00	SUCCESS	KAFKA_STREAM	2026-11-21 11:22:27
41	TXN-20261121-HV5SK	20261121	4	5	3	Nasi Goreng Spesial	FOOD	4	16000.00	64000.00	SUCCESS	REST_API	2026-11-21 09:46:02
146	TXN-20261121-CLUAM	20261121	21	5	3	Mie Goreng Jawa	FOOD	2	15000.00	30000.00	SUCCESS	REST_API	2026-11-21 19:51:17
65	TXN-20261121-DH56K	20261121	6	4	3	Americano Ice	BEVERAGE	1	10000.00	10000.00	SUCCESS	REST_API	2026-11-21 11:45:09
71	TXN-20261121-HTMT2	20261121	20	3	1	Ayam Geprek Keju Mozarella	FOOD	2	20000.00	40000.00	SUCCESS	REST_API	2026-11-21 12:29:48
88	TXN-20261121-1JA3E	20261121	8	4	3	Matcha Latte	BEVERAGE	2	15000.00	30000.00	SUCCESS	REST_API	2026-11-21 13:47:27
17	TXN-20261121-NYTY0	20261121	9	2	2	Kerupuk Kaleng	SNACK	1	2000.00	2000.00	SUCCESS	REST_API	2026-11-21 07:38:35
141	TXN-20261121-GD3XA	20261121	7	2	1	Soto Daging Sapi	FOOD	5	22000.00	110000.00	SUCCESS	KAFKA_STREAM	2026-11-21 19:29:52
131	TXN-20261121-M0I8W	20261121	4	2	3	Soto Daging Sapi	FOOD	2	22000.00	44000.00	SUCCESS	REST_API	2026-11-21 18:19:33
48	TXN-20261121-EM2RH	20261121	15	2	3	Soto Ayam Komplit	FOOD	2	18000.00	36000.00	SUCCESS	REST_API	2026-11-21 10:15:43
135	TXN-20261121-MAVBE	20261121	1	3	2	Ayam Geprek Sambal Korek	FOOD	1	15000.00	15000.00	SUCCESS	KAFKA_STREAM	2026-11-21 18:38:26
52	TXN-20261121-UBTZ4	20261121	7	5	2	Pisang Coklat Crispy	SNACK	1	8000.00	8000.00	SUCCESS	REST_API	2026-11-21 10:33:08
77	TXN-20261121-TPY39	20261121	20	3	3	Jamur Crispy	SNACK	2	8000.00	16000.00	SUCCESS	KAFKA_STREAM	2026-11-21 12:57:51
36	TXN-20261121-LOA32	20261121	16	2	3	Es Jeruk Peras	BEVERAGE	1	5000.00	5000.00	SUCCESS	KAFKA_STREAM	2026-11-21 09:12:25
15	TXN-20261121-L9FBN	20261121	21	5	3	Air Mineral	BEVERAGE	2	3000.00	6000.00	SUCCESS	KAFKA_STREAM	2026-11-21 07:27:43
30	TXN-20261121-JR1SA	20261121	13	3	2	Jamur Crispy	SNACK	1	8000.00	8000.00	SUCCESS	REST_API	2026-11-21 08:33:05
4	TXN-20261121-EXP04	20261121	4	1	3	Nasi Rawon Daging	FOOD	1	20000.00	20000.00	SUCCESS	REST_API	2026-11-21 09:00:00
103	TXN-20261121-NH1UM	20261121	17	3	3	Ayam Geprek Sambal Korek	FOOD	1	15000.00	15000.00	SUCCESS	KAFKA_STREAM	2026-11-21 15:28:27
142	TXN-20261121-M2PO0	20261121	1	1	4	Nasi Rames Barokah	FOOD	2	15000.00	30000.00	SUCCESS	KAFKA_STREAM	2026-11-21 19:33:38
107	TXN-20261121-T0F34	20261121	17	3	1	Ayam Geprek Keju Mozarella	FOOD	1	20000.00	20000.00	SUCCESS	KAFKA_STREAM	2026-11-21 15:50:45
37	TXN-20261121-SI340	20261121	16	4	3	Matcha Latte	BEVERAGE	1	15000.00	15000.00	SUCCESS	KAFKA_STREAM	2026-11-21 09:13:59
139	TXN-20261121-LDIWV	20261121	16	3	3	Ayam Geprek Sambal Korek	FOOD	1	15000.00	15000.00	SUCCESS	KAFKA_STREAM	2026-11-21 19:24:01
38	TXN-20261121-7BVG4	20261121	16	4	2	Kentang Goreng	SNACK	1	10000.00	10000.00	SUCCESS	KAFKA_STREAM	2026-11-21 09:30:33
2	TXN-20261121-EXP02	20261121	2	2	2	Es Teh Manis	BEVERAGE	1	5000.00	5000.00	SUCCESS	CSV_BATCH	2026-11-21 08:15:00
100	TXN-20261121-W7T2W	20261121	22	2	3	Es Jeruk Peras	BEVERAGE	1	5000.00	5000.00	SUCCESS	REST_API	2026-11-21 15:01:34
23	TXN-20261121-I2XCJ	20261121	16	5	3	Air Mineral	BEVERAGE	2	3000.00	6000.00	SUCCESS	KAFKA_STREAM	2026-11-21 08:08:15
86	TXN-20261121-G6Y79	20261121	16	5	3	Mie Goreng Jawa	FOOD	1	15000.00	15000.00	PENDING	KAFKA_STREAM	2026-11-21 13:37:38
9	TXN-20261121-1VRFI	20261121	13	2	2	Soto Daging Sapi	FOOD	1	22000.00	22000.00	PENDING	REST_API	2026-11-21 07:07:31
53	TXN-20261121-3KVJ5	20261121	7	4	3	Matcha Latte	BEVERAGE	1	15000.00	15000.00	SUCCESS	KAFKA_STREAM	2026-11-21 10:44:25
61	TXN-20261121-I7OTA	20261121	11	4	3	Americano Ice	BEVERAGE	2	10000.00	20000.00	SUCCESS	REST_API	2026-11-21 11:29:23
46	TXN-20261121-3MJK9	20261121	7	5	2	Jus Alpukat	BEVERAGE	2	10000.00	20000.00	SUCCESS	KAFKA_STREAM	2026-11-21 10:08:41
81	TXN-20261121-WXPKY	20261121	7	1	1	Es Teh Manis	BEVERAGE	1	4000.00	4000.00	SUCCESS	KAFKA_STREAM	2026-11-21 13:03:07
43	TXN-20261121-XR9Q2	20261121	7	2	2	Soto Daging Sapi	FOOD	1	22000.00	22000.00	SUCCESS	KAFKA_STREAM	2026-11-21 10:00:14
69	TXN-20261121-IWSRM	20261121	4	1	3	Nasi Kuning Komplit	FOOD	1	13000.00	13000.00	SUCCESS	REST_API	2026-11-21 12:28:57
153	TXN-20261121-R6YKL	20261121	18	4	2	Kopi Susu Gula Aren	BEVERAGE	1	12000.00	12000.00	SUCCESS	CSV_BATCH	2026-11-21 08:29:25
154	TXN-20261121-I7KC6	20261121	14	4	3	Kentang Goreng	SNACK	1	10000.00	10000.00	SUCCESS	CSV_BATCH	2026-11-21 08:35:13
155	TXN-20261121-FLQ1N	20261121	4	4	3	Roti Bakar Coklat Keju	SNACK	3	12000.00	36000.00	SUCCESS	CSV_BATCH	2026-11-21 08:39:33
156	TXN-20261121-QF7HS	20261121	1	1	3	Es Teh Manis	BEVERAGE	1	4000.00	4000.00	PENDING	CSV_BATCH	2026-11-21 09:04:30
157	TXN-20261121-Q0CL7	20261121	17	5	3	Mie Goreng Jawa	FOOD	1	15000.00	15000.00	SUCCESS	CSV_BATCH	2026-11-21 09:21:38
158	TXN-20261121-6MA0A	20261121	17	2	3	Kerupuk Kaleng	SNACK	1	2000.00	2000.00	SUCCESS	CSV_BATCH	2026-11-21 09:28:40
159	TXN-20261121-13P0D	20261121	24	1	1	Nasi Rames Barokah	FOOD	1	15000.00	15000.00	SUCCESS	CSV_BATCH	2026-11-21 10:05:03
160	TXN-20261121-UHPGC	20261121	9	3	1	Ayam Geprek Sambal Korek	FOOD	1	15000.00	15000.00	SUCCESS	CSV_BATCH	2026-11-21 10:18:21
126	TXN-20261121-ELRNT	20261121	1	2	3	Es Jeruk Peras	BEVERAGE	1	5000.00	5000.00	SUCCESS	KAFKA_STREAM	2026-11-21 17:21:35
59	TXN-20261121-0G1TN	20261121	1	1	2	Es Teh Manis	BEVERAGE	1	4000.00	4000.00	SUCCESS	KAFKA_STREAM	2026-11-21 11:23:22
70	TXN-20261121-ZMGCO	20261121	18	3	3	Es Lemon Tea	BEVERAGE	1	6000.00	6000.00	SUCCESS	REST_API	2026-11-21 12:29:42
114	TXN-20261121-0JO82	20261121	7	1	3	Nasi Rames Barokah	FOOD	2	15000.00	30000.00	SUCCESS	KAFKA_STREAM	2026-11-21 16:05:59
78	TXN-20261121-R9K34	20261121	17	4	2	Americano Ice	BEVERAGE	2	10000.00	20000.00	SUCCESS	KAFKA_STREAM	2026-11-21 12:58:04
113	TXN-20261121-K4NIS	20261121	17	2	2	Soto Ayam Komplit	FOOD	2	18000.00	36000.00	SUCCESS	KAFKA_STREAM	2026-11-21 16:05:38
68	TXN-20261121-NHA45	20261121	10	5	1	Mie Goreng Jawa	FOOD	3	15000.00	45000.00	SUCCESS	KAFKA_STREAM	2026-11-21 11:57:15
5	TXN-20261121-EXP06	20261121	5	3	3	Tahu Bakso Goreng	SNACK	2	5000.00	10000.00	PENDING	KAFKA_STREAM	2026-11-21 09:20:00
161	TXN-20261121-47XNQ	20261121	16	5	1	Pisang Coklat Crispy	SNACK	2	8000.00	16000.00	SUCCESS	CSV_BATCH	2026-11-21 10:21:28
162	TXN-20261121-DLWVZ	20261121	19	2	2	Es Jeruk Peras	BEVERAGE	1	5000.00	5000.00	SUCCESS	CSV_BATCH	2026-11-21 10:54:46
164	TXN-20261121-H1SZ0	20261121	14	5	2	Pisang Coklat Crispy	SNACK	1	8000.00	8000.00	SUCCESS	CSV_BATCH	2026-11-21 11:19:41
165	TXN-20261121-ZE1FI	20261121	11	3	3	Es Lemon Tea	BEVERAGE	2	6000.00	12000.00	SUCCESS	CSV_BATCH	2026-11-21 11:42:47
166	TXN-20261121-UGWQA	20261121	10	2	1	Kerupuk Kaleng	SNACK	1	2000.00	2000.00	SUCCESS	CSV_BATCH	2026-11-21 12:22:46
167	TXN-20261121-52PSO	20261121	15	3	3	Es Lemon Tea	BEVERAGE	1	6000.00	6000.00	SUCCESS	CSV_BATCH	2026-11-21 12:24:54
168	TXN-20261121-24KK5	20261121	16	4	3	Kentang Goreng	SNACK	1	10000.00	10000.00	SUCCESS	CSV_BATCH	2026-11-21 12:32:17
169	TXN-20261121-IWNXX	20261121	10	1	3	Nasi Rames Barokah	FOOD	1	15000.00	15000.00	SUCCESS	CSV_BATCH	2026-11-21 12:32:25
170	TXN-20261121-UH9DF	20261121	19	5	3	Pisang Coklat Crispy	SNACK	4	8000.00	32000.00	SUCCESS	CSV_BATCH	2026-11-21 12:33:03
171	TXN-20261121-SRN24	20261121	21	2	3	Soto Ayam Komplit	FOOD	3	18000.00	54000.00	SUCCESS	CSV_BATCH	2026-11-21 12:40:40
172	TXN-20261121-PRO0K	20261121	3	2	3	Soto Ayam Komplit	FOOD	1	18000.00	18000.00	SUCCESS	CSV_BATCH	2026-11-21 13:05:29
173	TXN-20261121-N33F1	20261121	15	1	3	Nasi Rames Barokah	FOOD	3	15000.00	45000.00	SUCCESS	CSV_BATCH	2026-11-21 13:57:48
19	TXN-20261121-8VZAI	20261121	10	3	3	Ayam Geprek Sambal Korek	FOOD	1	15000.00	15000.00	SUCCESS	KAFKA_STREAM	2026-11-21 07:52:17
62	TXN-20261121-77LZV	20261121	20	3	3	Jamur Crispy	SNACK	2	8000.00	16000.00	SUCCESS	REST_API	2026-11-21 11:31:10
129	TXN-20261121-QO8HJ	20261121	1	3	2	Ayam Geprek Sambal Korek	FOOD	1	15000.00	15000.00	SUCCESS	KAFKA_STREAM	2026-11-21 18:06:26
13	TXN-20261121-W4DM0	20261121	20	2	4	Soto Daging Sapi	FOOD	1	22000.00	22000.00	SUCCESS	KAFKA_STREAM	2026-11-21 07:15:17
35	TXN-20261121-U6G37	20261121	6	4	4	Kentang Goreng	SNACK	1	10000.00	10000.00	SUCCESS	REST_API	2026-11-21 09:10:51
145	TXN-20261121-LOM4F	20261121	12	4	3	Kopi Susu Gula Aren	BEVERAGE	1	12000.00	12000.00	SUCCESS	REST_API	2026-11-21 19:48:14
119	TXN-20261121-P2W3W	20261121	17	5	1	Pisang Coklat Crispy	SNACK	1	8000.00	8000.00	PENDING	KAFKA_STREAM	2026-11-21 16:46:10
97	TXN-20261121-EQ2E1	20261121	1	5	3	Air Mineral	BEVERAGE	1	3000.00	3000.00	SUCCESS	KAFKA_STREAM	2026-11-21 14:49:53
197	TXN-20261121-0K6X9	20261121	4	4	3	Kopi Susu Gula Aren	BEVERAGE	1	12000.00	12000.00	SUCCESS	REST_API	2026-11-21 07:24:19
174	TXN-20261121-9QK9Y	20261121	18	1	3	Es Teh Manis	BEVERAGE	1	4000.00	4000.00	SUCCESS	CSV_BATCH	2026-11-21 14:03:48
175	TXN-20261121-P7X9L	20261121	22	5	1	Nasi Goreng Spesial	FOOD	3	16000.00	48000.00	SUCCESS	CSV_BATCH	2026-11-21 14:34:40
176	TXN-20261121-72XMG	20261121	7	2	2	Es Jeruk Peras	BEVERAGE	1	5000.00	5000.00	SUCCESS	CSV_BATCH	2026-11-21 14:35:53
177	TXN-20261121-TS3VG	20261121	20	5	3	Mie Goreng Jawa	FOOD	1	15000.00	15000.00	SUCCESS	CSV_BATCH	2026-11-21 14:46:35
178	TXN-20261121-0AJC6	20261121	17	1	3	Nasi Rames Barokah	FOOD	1	15000.00	15000.00	SUCCESS	CSV_BATCH	2026-11-21 14:57:07
179	TXN-20261121-BSOQL	20261121	17	4	3	Matcha Latte	BEVERAGE	1	15000.00	15000.00	SUCCESS	CSV_BATCH	2026-11-21 15:22:53
180	TXN-20261121-KU3YK	20261121	10	1	2	Nasi Rames Barokah	FOOD	1	15000.00	15000.00	SUCCESS	CSV_BATCH	2026-11-21 15:48:57
181	TXN-20261121-960HM	20261121	17	1	1	Es Teh Manis	BEVERAGE	1	4000.00	4000.00	SUCCESS	CSV_BATCH	2026-11-21 15:50:09
182	TXN-20261121-7EUJO	20261121	9	5	2	Pisang Coklat Crispy	SNACK	1	8000.00	8000.00	SUCCESS	CSV_BATCH	2026-11-21 16:08:37
183	TXN-20261121-BPN1I	20261121	18	4	2	Americano Ice	BEVERAGE	1	10000.00	10000.00	SUCCESS	CSV_BATCH	2026-11-21 16:16:33
184	TXN-20261121-SK4VE	20261121	20	2	2	Soto Ayam Komplit	FOOD	1	18000.00	18000.00	SUCCESS	CSV_BATCH	2026-11-21 16:39:45
185	TXN-20261121-KAL2F	20261121	5	3	2	Ayam Geprek Keju Mozarella	FOOD	1	20000.00	20000.00	SUCCESS	CSV_BATCH	2026-11-21 17:11:39
55	TXN-20261121-SGGPT	20261121	1	1	2	Nasi Rames Barokah	FOOD	2	15000.00	30000.00	SUCCESS	KAFKA_STREAM	2026-11-21 10:55:02
137	TXN-20261121-R94WP	20261121	7	1	3	Es Teh Manis	BEVERAGE	3	4000.00	12000.00	PENDING	KAFKA_STREAM	2026-11-21 18:53:42
66	TXN-20261121-A4FS5	20261121	7	4	2	Kopi Susu Gula Aren	BEVERAGE	3	12000.00	36000.00	SUCCESS	KAFKA_STREAM	2026-11-21 11:46:13
56	TXN-20261121-V9CTI	20261121	17	2	1	Soto Daging Sapi	FOOD	1	22000.00	22000.00	SUCCESS	KAFKA_STREAM	2026-11-21 11:19:41
42	TXN-20261121-1W51F	20261121	16	3	2	Es Lemon Tea	BEVERAGE	1	6000.00	6000.00	SUCCESS	KAFKA_STREAM	2026-11-21 09:52:24
148	TXN-20261121-AV1ZV	20261121	8	1	3	Nasi Kuning Komplit	FOOD	2	13000.00	26000.00	SUCCESS	CSV_BATCH	2026-11-21 07:03:17
149	TXN-20261121-LYE16	20261121	21	4	2	Matcha Latte	BEVERAGE	3	15000.00	45000.00	SUCCESS	CSV_BATCH	2026-11-21 07:03:55
150	TXN-20261121-BUPMO	20261121	16	1	1	Nasi Rames Barokah	FOOD	1	15000.00	15000.00	SUCCESS	CSV_BATCH	2026-11-21 07:59:06
151	TXN-20261121-2HN8O	20261121	16	5	3	Nasi Goreng Spesial	FOOD	1	16000.00	16000.00	SUCCESS	CSV_BATCH	2026-11-21 08:01:21
152	TXN-20261121-HTEJB	20261121	1	2	3	Soto Ayam Komplit	FOOD	2	18000.00	36000.00	SUCCESS	CSV_BATCH	2026-11-21 08:12:31
84	TXN-20261121-3PMAF	20261121	23	5	3	Jus Alpukat	BEVERAGE	1	10000.00	10000.00	SUCCESS	REST_API	2026-11-21 13:15:00
133	TXN-20261121-X5DA9	20261121	14	4	2	Matcha Latte	BEVERAGE	2	15000.00	30000.00	SUCCESS	REST_API	2026-11-21 18:25:24
136	TXN-20261121-700ZI	20261121	10	2	3	Es Jeruk Peras	BEVERAGE	1	5000.00	5000.00	SUCCESS	KAFKA_STREAM	2026-11-21 18:40:07
39	TXN-20261121-AUB3B	20261121	7	2	3	Es Jeruk Peras	BEVERAGE	2	5000.00	10000.00	SUCCESS	KAFKA_STREAM	2026-11-21 09:36:17
92	TXN-20261121-YNR3A	20261121	17	2	1	Es Jeruk Peras	BEVERAGE	1	5000.00	5000.00	SUCCESS	KAFKA_STREAM	2026-11-21 14:12:20
82	TXN-20261121-1LS9P	20261121	7	1	3	Nasi Kuning Komplit	FOOD	1	13000.00	13000.00	SUCCESS	KAFKA_STREAM	2026-11-21 13:05:52
115	TXN-20261121-JZWWC	20261121	7	1	3	Nasi Rames Barokah	FOOD	3	15000.00	45000.00	SUCCESS	KAFKA_STREAM	2026-11-21 16:12:05
76	TXN-20261121-2FE1C	20261121	16	4	4	Kentang Goreng	SNACK	2	10000.00	20000.00	SUCCESS	REST_API	2026-11-21 12:49:38
3	TXN-20261121-EXP03	20261121	3	3	1	Pisang Goreng Keju	SNACK	3	4000.00	12000.00	SUCCESS	REST_API	2026-11-21 08:35:00
40	TXN-20261121-0CI8Y	20261121	7	3	1	Ayam Geprek Keju Mozarella	FOOD	1	20000.00	20000.00	SUCCESS	KAFKA_STREAM	2026-11-21 09:44:25
6	TXN-20261121-1YHMN	20261121	7	4	2	Matcha Latte	BEVERAGE	1	15000.00	15000.00	SUCCESS	KAFKA_STREAM	2026-11-21 07:00:05
124	TXN-20261121-T4RRA	20261121	17	4	2	Kentang Goreng	SNACK	1	10000.00	10000.00	SUCCESS	KAFKA_STREAM	2026-11-21 17:14:29
122	TXN-20261121-HU7GQ	20261121	10	5	2	Pisang Coklat Crispy	SNACK	1	8000.00	8000.00	SUCCESS	KAFKA_STREAM	2026-11-21 17:11:10
130	TXN-20261121-7S5FL	20261121	7	4	2	Kopi Susu Gula Aren	BEVERAGE	4	12000.00	48000.00	SUCCESS	KAFKA_STREAM	2026-11-21 18:11:24
22	TXN-20261121-MPAQH	20261121	9	1	2	Tempe Mendoan	SNACK	1	5000.00	5000.00	PENDING	REST_API	2026-11-21 08:01:19
31	TXN-20261121-O7BW4	20261121	17	3	2	Ayam Geprek Sambal Korek	FOOD	2	15000.00	30000.00	SUCCESS	REST_API	2026-11-21 08:37:42
67	TXN-20261121-LMGNC	20261121	10	1	2	Nasi Rames Barokah	FOOD	2	15000.00	30000.00	SUCCESS	KAFKA_STREAM	2026-11-21 11:49:08
74	TXN-20261121-T9PR1	20261121	1	5	2	Mie Goreng Jawa	FOOD	1	15000.00	15000.00	SUCCESS	KAFKA_STREAM	2026-11-21 12:44:15
79	TXN-20261121-BMZ2J	20261121	17	4	1	Matcha Latte	BEVERAGE	1	15000.00	15000.00	SUCCESS	KAFKA_STREAM	2026-11-21 12:58:08
12	TXN-20261121-GTESI	20261121	21	3	2	Es Lemon Tea	BEVERAGE	3	6000.00	18000.00	SUCCESS	KAFKA_STREAM	2026-11-21 07:10:47
132	TXN-20261121-1NVUD	20261121	16	2	3	Kerupuk Kaleng	SNACK	2	2000.00	4000.00	SUCCESS	KAFKA_STREAM	2026-11-21 18:25:06
75	TXN-20261121-LW5QT	20261121	17	5	3	Air Mineral	BEVERAGE	3	3000.00	9000.00	SUCCESS	KAFKA_STREAM	2026-11-21 12:48:31
27	TXN-20261121-RYJAJ	20261121	5	2	2	Soto Daging Sapi	FOOD	2	22000.00	44000.00	SUCCESS	REST_API	2026-11-21 08:24:54
117	TXN-20261121-L7X18	20261121	24	5	2	Pisang Coklat Crispy	SNACK	1	8000.00	8000.00	SUCCESS	REST_API	2026-11-21 16:31:37
89	TXN-20261121-0TQ4A	20261121	10	3	3	Ayam Geprek Keju Mozarella	FOOD	2	20000.00	40000.00	SUCCESS	KAFKA_STREAM	2026-11-21 13:49:48
228	TXN-20261121-7LBG1	20261121	8	2	1	Soto Daging Sapi	FOOD	1	22000.00	22000.00	SUCCESS	REST_API	2026-11-21 17:10:40
224	TXN-20261121-WQ8D9	20261121	16	2	2	Kerupuk Kaleng	SNACK	2	2000.00	4000.00	SUCCESS	REST_API	2026-11-21 16:03:25
203	TXN-20261121-54EET	20261121	5	4	1	Matcha Latte	BEVERAGE	1	15000.00	15000.00	SUCCESS	REST_API	2026-11-21 09:16:13
198	TXN-20261121-RTBR9	20261121	11	3	3	Ayam Geprek Sambal Korek	FOOD	1	15000.00	15000.00	SUCCESS	REST_API	2026-11-21 07:44:36
194	TXN-20261121-DCLGU	20261121	7	4	3	Kentang Goreng	SNACK	1	10000.00	10000.00	SUCCESS	REST_API	2026-11-21 07:16:06
206	TXN-20261121-PXW6A	20261121	20	3	1	Es Lemon Tea	BEVERAGE	3	6000.00	18000.00	SUCCESS	REST_API	2026-11-21 09:36:51
218	TXN-20261121-9GOHW	20261121	14	2	3	Soto Ayam Komplit	FOOD	2	18000.00	36000.00	PENDING	REST_API	2026-11-21 14:02:37
199	TXN-20261121-UHDLI	20261121	20	2	2	Soto Ayam Komplit	FOOD	1	18000.00	18000.00	SUCCESS	REST_API	2026-11-21 08:07:08
223	TXN-20261121-2A2T5	20261121	2	4	3	Matcha Latte	BEVERAGE	1	15000.00	15000.00	SUCCESS	REST_API	2026-11-21 15:43:03
237	TXN-20261121-Q76HO	20261121	10	3	2	Es Lemon Tea	BEVERAGE	2	6000.00	12000.00	PENDING	REST_API	2026-11-21 18:44:24
221	TXN-20261121-RV7QN	20261121	20	5	3	Air Mineral	BEVERAGE	1	3000.00	3000.00	SUCCESS	REST_API	2026-11-21 14:46:17
225	TXN-20261121-4NOU8	20261121	5	4	3	Kentang Goreng	SNACK	1	10000.00	10000.00	SUCCESS	REST_API	2026-11-21 16:29:20
229	TXN-20261121-F8MC5	20261121	23	1	3	Nasi Rames Barokah	FOOD	3	15000.00	45000.00	SUCCESS	REST_API	2026-11-21 17:22:37
219	TXN-20261121-X5E4R	20261121	6	2	3	Soto Daging Sapi	FOOD	1	22000.00	22000.00	SUCCESS	REST_API	2026-11-21 14:24:43
195	TXN-20261121-8ZWSV	20261121	21	1	3	Nasi Kuning Komplit	FOOD	2	13000.00	26000.00	SUCCESS	REST_API	2026-11-21 07:17:32
212	TXN-20261121-5PX5P	20261121	12	3	3	Ayam Geprek Sambal Korek	FOOD	1	15000.00	15000.00	SUCCESS	REST_API	2026-11-21 12:49:16
230	TXN-20261121-GZF03	20261121	14	1	2	Nasi Kuning Komplit	FOOD	3	13000.00	39000.00	SUCCESS	REST_API	2026-11-21 17:27:34
238	TXN-20261121-715XQ	20261121	12	5	2	Nasi Goreng Spesial	FOOD	3	16000.00	48000.00	SUCCESS	REST_API	2026-11-21 19:25:52
207	TXN-20261121-396MD	20261121	9	2	3	Es Jeruk Peras	BEVERAGE	1	5000.00	5000.00	SUCCESS	REST_API	2026-11-21 10:30:04
234	TXN-20261121-YGBBQ	20261121	20	3	2	Jamur Crispy	SNACK	1	8000.00	8000.00	SUCCESS	REST_API	2026-11-21 18:06:57
226	TXN-20261121-0AL02	20261121	15	1	3	Nasi Kuning Komplit	FOOD	2	13000.00	26000.00	SUCCESS	REST_API	2026-11-21 16:39:23
200	TXN-20261121-LBSY0	20261121	25	3	4	Ayam Geprek Keju Mozarella	FOOD	1	20000.00	20000.00	SUCCESS	REST_API	2026-11-21 08:21:53
209	TXN-20261121-4IPJ4	20261121	2	1	1	Nasi Kuning Komplit	FOOD	1	13000.00	13000.00	SUCCESS	REST_API	2026-11-21 11:17:30
235	TXN-20261121-4NI8T	20261121	6	5	3	Pisang Coklat Crispy	SNACK	1	8000.00	8000.00	SUCCESS	REST_API	2026-11-21 18:12:38
232	TXN-20261121-199N9	20261121	16	2	2	Kerupuk Kaleng	SNACK	1	2000.00	2000.00	SUCCESS	REST_API	2026-11-21 17:45:14
205	TXN-20261121-FW7W3	20261121	3	3	2	Ayam Geprek Sambal Korek	FOOD	1	15000.00	15000.00	SUCCESS	REST_API	2026-11-21 09:22:55
233	TXN-20261121-N79HD	20261121	18	4	1	Kopi Susu Gula Aren	BEVERAGE	3	12000.00	36000.00	SUCCESS	REST_API	2026-11-21 18:01:35
201	TXN-20261121-N55AI	20261121	7	4	2	Kopi Susu Gula Aren	BEVERAGE	1	12000.00	12000.00	SUCCESS	REST_API	2026-11-21 08:52:25
208	TXN-20261121-SD42I	20261121	9	5	3	Air Mineral	BEVERAGE	2	3000.00	6000.00	SUCCESS	REST_API	2026-11-21 10:52:08
222	TXN-20261121-42BOE	20261121	10	5	3	Mie Goreng Jawa	FOOD	1	15000.00	15000.00	SUCCESS	REST_API	2026-11-21 15:25:31
196	TXN-20261121-4WL8Q	20261121	18	5	1	Jus Alpukat	BEVERAGE	1	10000.00	10000.00	SUCCESS	REST_API	2026-11-21 07:23:35
214	TXN-20261121-U4W4M	20261121	21	2	2	Kerupuk Kaleng	SNACK	1	2000.00	2000.00	SUCCESS	REST_API	2026-11-21 13:21:55
227	TXN-20261121-3IWSW	20261121	14	1	3	Nasi Kuning Komplit	FOOD	1	13000.00	13000.00	PENDING	REST_API	2026-11-21 17:05:47
202	TXN-20261121-KDOD9	20261121	10	3	1	Jamur Crispy	SNACK	2	8000.00	16000.00	SUCCESS	REST_API	2026-11-21 09:00:25
210	TXN-20261121-1KHDZ	20261121	4	3	2	Ayam Geprek Keju Mozarella	FOOD	2	20000.00	40000.00	SUCCESS	REST_API	2026-11-21 11:36:12
213	TXN-20261121-2T6Q3	20261121	2	5	3	Pisang Coklat Crispy	SNACK	1	8000.00	8000.00	SUCCESS	REST_API	2026-11-21 13:14:10
231	TXN-20261121-YC9V8	20261121	2	1	2	Nasi Rames Barokah	FOOD	1	15000.00	15000.00	SUCCESS	REST_API	2026-11-21 17:38:24
215	TXN-20261121-DJ1NL	20261121	25	2	2	Soto Daging Sapi	FOOD	4	22000.00	88000.00	SUCCESS	REST_API	2026-11-21 13:33:37
220	TXN-20261121-FD4PN	20261121	6	1	1	Nasi Rames Barokah	FOOD	1	15000.00	15000.00	SUCCESS	REST_API	2026-11-21 14:37:39
236	TXN-20261121-8LOZU	20261121	24	3	2	Ayam Geprek Keju Mozarella	FOOD	1	20000.00	20000.00	SUCCESS	REST_API	2026-11-21 18:41:26
211	TXN-20261121-X2MV4	20261121	12	3	3	Jamur Crispy	SNACK	2	8000.00	16000.00	SUCCESS	REST_API	2026-11-21 12:20:57
204	TXN-20261121-V8JII	20261121	14	4	3	Matcha Latte	BEVERAGE	2	15000.00	30000.00	PENDING	REST_API	2026-11-21 09:17:51
216	TXN-20261121-ZIBMH	20261121	2	4	3	Americano Ice	BEVERAGE	2	10000.00	20000.00	SUCCESS	REST_API	2026-11-21 13:40:09
217	TXN-20261121-QHMVW	20261121	11	1	1	Nasi Kuning Komplit	FOOD	1	13000.00	13000.00	SUCCESS	REST_API	2026-11-21 13:46:27
\.


--
-- Data for Name: stg_canteen_transactions; Type: TABLE DATA; Schema: staging; Owner: warehouse_user
--

COPY staging.stg_canteen_transactions (transaction_id, "timestamp", student_id, student_name, campus_major, canteen_stall_id, canteen_stall_name, item_name, item_category, quantity, unit_price, total_amount, payment_method, payment_status, source_channel, _ingested_at, _source_channel, _raw_source_file, _batch_id, _pipeline_batch_id, transaction_date) FROM stdin;
TXN-20261121-09JFX	2026-11-21 11:22:27	STD-2024-022	Clarissa Olivia	Sains Data Terapan	STALL-02	Warung Soto Lamongan	Kerupuk Kaleng	SNACK	1	2000.00	2000.00	QRIS	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-0AL02	2026-11-21 16:39:23	STD-2024-016	Maya Anggraini	Teknik Elektro	STALL-01	Kantin Barokah	Nasi Kuning Komplit	FOOD	2	13000.00	26000.00	QRIS	SUCCESS	REST_API	2026-11-24 03:44:53.355691	REST_API	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-0CI8Y	2026-11-21 09:44:25	STD-2024-007	Putri Maharani	Teknik Komputer	STALL-03	Ayam Geprek Kampus	Ayam Geprek Keju Mozarella	FOOD	1	20000.00	20000.00	CASH	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-0K6X9	2026-11-21 07:24:19	STD-2024-004	Siti Rahma	Sains Data Terapan	STALL-04	Kedai Kopi Mahasiswa	Kopi Susu Gula Aren	BEVERAGE	1	12000.00	12000.00	QRIS	SUCCESS	REST_API	2026-11-24 03:44:53.355691	REST_API	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-15PKY	2026-11-21 10:19:10	STD-2024-014	Nabila Azzahra	Teknik Informatika	STALL-01	Kantin Barokah	Nasi Rames Barokah	FOOD	3	15000.00	45000.00	QRIS	SUCCESS	REST_API	2026-11-23 11:57:45.864718	REST_API	BATCH-20261123-manual__task54_integration_20261123_valid.json	BATCH-20261123-manual__task54_integration_20261123	BATCH-20261123-manual__task54_integration_20261123	2026-11-21
TXN-20261121-199N9	2026-11-21 17:45:14	STD-2024-017	Yoga Pratama	Teknik Telekomunikasi	STALL-02	Warung Soto Lamongan	Kerupuk Kaleng	SNACK	1	2000.00	2000.00	KTM_PAY	SUCCESS	REST_API	2026-11-24 03:44:53.355691	REST_API	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-1D9I6	2026-11-21 15:56:41	STD-2024-005	Budi Santoso	Teknik Elektro	STALL-01	Kantin Barokah	Tempe Mendoan	SNACK	2	5000.00	10000.00	CASH	SUCCESS	REST_API	2026-11-23 11:57:45.864718	REST_API	BATCH-20261123-manual__task54_integration_20261123_valid.json	BATCH-20261123-manual__task54_integration_20261123	BATCH-20261123-manual__task54_integration_20261123	2026-11-21
TXN-20261121-1JA3E	2026-11-21 13:47:27	STD-2024-008	Fajar Nugraha	Teknik Elektro	STALL-04	Kedai Kopi Mahasiswa	Matcha Latte	BEVERAGE	2	15000.00	30000.00	QRIS	SUCCESS	REST_API	2026-11-23 11:57:45.864718	REST_API	BATCH-20261123-manual__task54_integration_20261123_valid.json	BATCH-20261123-manual__task54_integration_20261123	BATCH-20261123-manual__task54_integration_20261123	2026-11-21
TXN-20261121-1KHDZ	2026-11-21 11:36:12	STD-2024-004	Siti Rahma	Sains Data Terapan	STALL-03	Ayam Geprek Kampus	Ayam Geprek Keju Mozarella	FOOD	2	20000.00	40000.00	KTM_PAY	SUCCESS	REST_API	2026-11-24 03:44:53.355691	REST_API	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-1LS9P	2026-11-21 13:05:52	STD-2024-007	Putri Maharani	Teknik Komputer	STALL-01	Kantin Barokah	Nasi Kuning Komplit	FOOD	1	13000.00	13000.00	QRIS	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-1NVUD	2026-11-21 18:25:06	STD-2024-017	Yoga Pratama	Teknik Telekomunikasi	STALL-02	Warung Soto Lamongan	Kerupuk Kaleng	SNACK	2	2000.00	4000.00	QRIS	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-1PJRL	2026-11-21 11:34:27	STD-2024-021	Kevin Sanjaya	Teknik Elektro	STALL-03	Ayam Geprek Kampus	Ayam Geprek Keju Mozarella	FOOD	1	20000.00	20000.00	QRIS	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-1VRFI	2026-11-21 07:07:31	STD-2024-014	Nabila Azzahra	Teknik Informatika	STALL-02	Warung Soto Lamongan	Soto Daging Sapi	FOOD	1	22000.00	22000.00	KTM_PAY	PENDING	REST_API	2026-11-23 11:57:45.864718	REST_API	BATCH-20261123-manual__task54_integration_20261123_valid.json	BATCH-20261123-manual__task54_integration_20261123	BATCH-20261123-manual__task54_integration_20261123	2026-11-21
TXN-20261121-1W51F	2026-11-21 09:52:24	STD-2024-017	Yoga Pratama	Teknik Telekomunikasi	STALL-03	Ayam Geprek Kampus	Es Lemon Tea	BEVERAGE	1	6000.00	6000.00	KTM_PAY	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-13X0B	2026-11-21 15:52:53	STD-2024-018	Tiara Andini	Sains Data Terapan	STALL-02	Warung Soto Lamongan	Kerupuk Kaleng	SNACK	1	2000.00	2000.00	QRIS	SUCCESS	REST_API	2026-11-23 11:57:45.864718	REST_API	BATCH-20261123-manual__task54_integration_20261123_valid.json	BATCH-20261123-manual__task54_integration_20261123	BATCH-20261123-manual__task54_integration_20261123	2026-11-21
TXN-20261121-3M0IV	2026-11-21 15:34:44	STD-2024-021	Kevin Sanjaya	Teknik Elektro	STALL-02	Warung Soto Lamongan	Kerupuk Kaleng	SNACK	1	2000.00	2000.00	QRIS	SUCCESS	REST_API	2026-11-23 11:57:45.864718	REST_API	BATCH-20261123-manual__task54_integration_20261123_valid.json	BATCH-20261123-manual__task54_integration_20261123	BATCH-20261123-manual__task54_integration_20261123	2026-11-21
TXN-20261121-0AJC6	2026-11-21 14:57:07	STD-2024-018	Tiara Andini	Sains Data Terapan	STALL-01	Kantin Barokah	Nasi Rames Barokah	FOOD	1	15000.00	15000.00	QRIS	SUCCESS	CSV_BATCH	2026-11-24 03:44:53.355691	CSV_BATCH	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-0G1TN	2026-11-21 11:23:22	STD-2024-001	Rizky Pratama	Sains Data Terapan	STALL-01	Kantin Barokah	Es Teh Manis	BEVERAGE	1	4000.00	4000.00	KTM_PAY	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-0JO82	2026-11-21 16:05:59	STD-2024-007	Putri Maharani	Teknik Komputer	STALL-01	Kantin Barokah	Nasi Rames Barokah	FOOD	2	15000.00	30000.00	QRIS	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-0TQ4A	2026-11-21 13:49:48	STD-2024-011	Dimas Saputra	Teknik Informatika	STALL-03	Ayam Geprek Kampus	Ayam Geprek Keju Mozarella	FOOD	2	20000.00	40000.00	QRIS	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-13P0D	2026-11-21 10:05:03	STD-2024-025	Ilham Pratama	Teknik Komputer	STALL-01	Kantin Barokah	Nasi Rames Barokah	FOOD	1	15000.00	15000.00	CASH	SUCCESS	CSV_BATCH	2026-11-24 03:44:53.355691	CSV_BATCH	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-1YHMN	2026-11-21 07:00:05	STD-2024-007	Putri Maharani	Teknik Komputer	STALL-04	Kedai Kopi Mahasiswa	Matcha Latte	BEVERAGE	1	15000.00	15000.00	KTM_PAY	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-24KK5	2026-11-21 12:32:17	STD-2024-017	Yoga Pratama	Teknik Telekomunikasi	STALL-04	Kedai Kopi Mahasiswa	Kentang Goreng	SNACK	1	10000.00	10000.00	QRIS	SUCCESS	CSV_BATCH	2026-11-24 03:44:53.355691	CSV_BATCH	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-2A2T5	2026-11-21 15:43:03	STD-2024-002	Ahmad Fauzan	Teknik Informatika	STALL-04	Kedai Kopi Mahasiswa	Matcha Latte	BEVERAGE	1	15000.00	15000.00	QRIS	SUCCESS	REST_API	2026-11-24 03:44:53.355691	REST_API	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-2FE1C	2026-11-21 12:49:38	STD-2024-017	Yoga Pratama	Teknik Telekomunikasi	STALL-04	Kedai Kopi Mahasiswa	Kentang Goreng	SNACK	2	10000.00	20000.00	BANK_TRANSFER	SUCCESS	REST_API	2026-11-23 11:57:45.864718	REST_API	BATCH-20261123-manual__task54_integration_20261123_valid.json	BATCH-20261123-manual__task54_integration_20261123	BATCH-20261123-manual__task54_integration_20261123	2026-11-21
TXN-20261121-2HN8O	2026-11-21 08:01:21	STD-2024-017	Yoga Pratama	Teknik Telekomunikasi	STALL-05	Dapur Mbak Sri	Nasi Goreng Spesial	FOOD	1	16000.00	16000.00	QRIS	SUCCESS	CSV_BATCH	2026-11-24 03:44:53.355691	CSV_BATCH	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-2HYNO	2026-11-21 18:54:08	STD-2024-017	Yoga Pratama	Teknik Telekomunikasi	STALL-04	Kedai Kopi Mahasiswa	Americano Ice	BEVERAGE	2	10000.00	20000.00	CASH	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-2RC13	2026-11-21 15:02:25	STD-2024-018	Tiara Andini	Sains Data Terapan	STALL-01	Kantin Barokah	Nasi Kuning Komplit	FOOD	1	13000.00	13000.00	QRIS	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-2T6Q3	2026-11-21 13:14:10	STD-2024-002	Ahmad Fauzan	Teknik Informatika	STALL-05	Dapur Mbak Sri	Pisang Coklat Crispy	SNACK	1	8000.00	8000.00	QRIS	SUCCESS	REST_API	2026-11-24 03:44:53.355691	REST_API	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-2WHNQ	2026-11-21 07:09:31	STD-2024-017	Yoga Pratama	Teknik Telekomunikasi	STALL-01	Kantin Barokah	Nasi Kuning Komplit	FOOD	1	13000.00	13000.00	BANK_TRANSFER	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-304LF	2026-11-21 15:26:38	STD-2024-017	Yoga Pratama	Teknik Telekomunikasi	STALL-04	Kedai Kopi Mahasiswa	Kopi Susu Gula Aren	BEVERAGE	1	12000.00	12000.00	BANK_TRANSFER	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-396MD	2026-11-21 10:30:04	STD-2024-010	Annisa Permata	Teknik Komputer	STALL-02	Warung Soto Lamongan	Es Jeruk Peras	BEVERAGE	1	5000.00	5000.00	QRIS	SUCCESS	REST_API	2026-11-24 03:44:53.355691	REST_API	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-3IWSW	2026-11-21 17:05:47	STD-2024-015	Reza Rahardian	Teknik Komputer	STALL-01	Kantin Barokah	Nasi Kuning Komplit	FOOD	1	13000.00	13000.00	QRIS	PENDING	REST_API	2026-11-24 03:44:53.355691	REST_API	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-3KVJ5	2026-11-21 10:44:25	STD-2024-007	Putri Maharani	Teknik Komputer	STALL-04	Kedai Kopi Mahasiswa	Matcha Latte	BEVERAGE	1	15000.00	15000.00	QRIS	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-3MJK9	2026-11-21 10:08:41	STD-2024-007	Putri Maharani	Teknik Komputer	STALL-05	Dapur Mbak Sri	Jus Alpukat	BEVERAGE	2	10000.00	20000.00	KTM_PAY	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-3PMAF	2026-11-21 13:15:00	STD-2024-024	Alifia Zahra	Teknik Informatika	STALL-05	Dapur Mbak Sri	Jus Alpukat	BEVERAGE	1	10000.00	10000.00	QRIS	SUCCESS	REST_API	2026-11-23 11:57:45.864718	REST_API	BATCH-20261123-manual__task54_integration_20261123_valid.json	BATCH-20261123-manual__task54_integration_20261123	BATCH-20261123-manual__task54_integration_20261123	2026-11-21
TXN-20261121-42BOE	2026-11-21 15:25:31	STD-2024-011	Dimas Saputra	Teknik Informatika	STALL-05	Dapur Mbak Sri	Mie Goreng Jawa	FOOD	1	15000.00	15000.00	QRIS	SUCCESS	REST_API	2026-11-24 03:44:53.355691	REST_API	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-42QUO	2026-11-21 17:17:15	STD-2024-014	Nabila Azzahra	Teknik Informatika	STALL-01	Kantin Barokah	Nasi Rames Barokah	FOOD	1	15000.00	15000.00	QRIS	SUCCESS	REST_API	2026-11-23 11:57:45.864718	REST_API	BATCH-20261123-manual__task54_integration_20261123_valid.json	BATCH-20261123-manual__task54_integration_20261123	BATCH-20261123-manual__task54_integration_20261123	2026-11-21
TXN-20261121-47XNQ	2026-11-21 10:21:28	STD-2024-017	Yoga Pratama	Teknik Telekomunikasi	STALL-05	Dapur Mbak Sri	Pisang Coklat Crispy	SNACK	2	8000.00	16000.00	CASH	SUCCESS	CSV_BATCH	2026-11-24 03:44:53.355691	CSV_BATCH	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-4IPJ4	2026-11-21 11:17:30	STD-2024-002	Ahmad Fauzan	Teknik Informatika	STALL-01	Kantin Barokah	Nasi Kuning Komplit	FOOD	1	13000.00	13000.00	CASH	SUCCESS	REST_API	2026-11-24 03:44:53.355691	REST_API	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-4NI8T	2026-11-21 18:12:38	STD-2024-005	Budi Santoso	Teknik Elektro	STALL-05	Dapur Mbak Sri	Pisang Coklat Crispy	SNACK	1	8000.00	8000.00	QRIS	SUCCESS	REST_API	2026-11-24 03:44:53.355691	REST_API	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-4NOU8	2026-11-21 16:29:20	STD-2024-006	Dewi Lestari	Teknik Telekomunikasi	STALL-04	Kedai Kopi Mahasiswa	Kentang Goreng	SNACK	1	10000.00	10000.00	QRIS	SUCCESS	REST_API	2026-11-24 03:44:53.355691	REST_API	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-4WL8Q	2026-11-21 07:23:35	STD-2024-019	Gilang Ramadhan	Teknik Informatika	STALL-05	Dapur Mbak Sri	Jus Alpukat	BEVERAGE	1	10000.00	10000.00	CASH	SUCCESS	REST_API	2026-11-24 03:44:53.355691	REST_API	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-4XDPT	2026-11-21 11:35:45	STD-2024-005	Budi Santoso	Teknik Elektro	STALL-01	Kantin Barokah	Nasi Kuning Komplit	FOOD	1	13000.00	13000.00	KTM_PAY	SUCCESS	REST_API	2026-11-23 11:57:45.864718	REST_API	BATCH-20261123-manual__task54_integration_20261123_valid.json	BATCH-20261123-manual__task54_integration_20261123	BATCH-20261123-manual__task54_integration_20261123	2026-11-21
TXN-20261121-52PSO	2026-11-21 12:24:54	STD-2024-016	Maya Anggraini	Teknik Elektro	STALL-03	Ayam Geprek Kampus	Es Lemon Tea	BEVERAGE	1	6000.00	6000.00	QRIS	SUCCESS	CSV_BATCH	2026-11-24 03:44:53.355691	CSV_BATCH	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-54EET	2026-11-21 09:16:13	STD-2024-006	Dewi Lestari	Teknik Telekomunikasi	STALL-04	Kedai Kopi Mahasiswa	Matcha Latte	BEVERAGE	1	15000.00	15000.00	CASH	SUCCESS	REST_API	2026-11-24 03:44:53.355691	REST_API	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-5FW4V	2026-11-21 17:11:44	STD-2024-011	Dimas Saputra	Teknik Informatika	STALL-04	Kedai Kopi Mahasiswa	Matcha Latte	BEVERAGE	2	15000.00	30000.00	KTM_PAY	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-5PX5P	2026-11-21 12:49:16	STD-2024-013	Farhan Maulana	Sains Data Terapan	STALL-03	Ayam Geprek Kampus	Ayam Geprek Sambal Korek	FOOD	1	15000.00	15000.00	QRIS	SUCCESS	REST_API	2026-11-24 03:44:53.355691	REST_API	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-61DDE	2026-11-21 17:09:00	STD-2024-018	Tiara Andini	Sains Data Terapan	STALL-02	Warung Soto Lamongan	Es Jeruk Peras	BEVERAGE	1	5000.00	5000.00	CASH	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-64YGT	2026-11-21 17:23:52	STD-2024-020	Fitri Handayani	Teknik Komputer	STALL-01	Kantin Barokah	Es Teh Manis	BEVERAGE	1	4000.00	4000.00	QRIS	SUCCESS	REST_API	2026-11-23 11:57:45.864718	REST_API	BATCH-20261123-manual__task54_integration_20261123_valid.json	BATCH-20261123-manual__task54_integration_20261123	BATCH-20261123-manual__task54_integration_20261123	2026-11-21
TXN-20261121-67F32	2026-11-21 15:55:55	STD-2024-001	Rizky Pratama	Sains Data Terapan	STALL-05	Dapur Mbak Sri	Air Mineral	BEVERAGE	1	3000.00	3000.00	QRIS	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-6G7LN	2026-11-21 10:22:23	STD-2024-023	Hendra Kurniawan	Teknik Telekomunikasi	STALL-01	Kantin Barokah	Tempe Mendoan	SNACK	1	5000.00	5000.00	QRIS	SUCCESS	REST_API	2026-11-23 11:57:45.864718	REST_API	BATCH-20261123-manual__task54_integration_20261123_valid.json	BATCH-20261123-manual__task54_integration_20261123	BATCH-20261123-manual__task54_integration_20261123	2026-11-21
TXN-20261121-6MA0A	2026-11-21 09:28:40	STD-2024-018	Tiara Andini	Sains Data Terapan	STALL-02	Warung Soto Lamongan	Kerupuk Kaleng	SNACK	1	2000.00	2000.00	QRIS	SUCCESS	CSV_BATCH	2026-11-24 03:44:53.355691	CSV_BATCH	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-700ZI	2026-11-21 18:40:07	STD-2024-011	Dimas Saputra	Teknik Informatika	STALL-02	Warung Soto Lamongan	Es Jeruk Peras	BEVERAGE	1	5000.00	5000.00	QRIS	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-715XQ	2026-11-21 19:25:52	STD-2024-013	Farhan Maulana	Sains Data Terapan	STALL-05	Dapur Mbak Sri	Nasi Goreng Spesial	FOOD	3	16000.00	48000.00	KTM_PAY	SUCCESS	REST_API	2026-11-24 03:44:53.355691	REST_API	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-72XMG	2026-11-21 14:35:53	STD-2024-007	Putri Maharani	Teknik Komputer	STALL-02	Warung Soto Lamongan	Es Jeruk Peras	BEVERAGE	1	5000.00	5000.00	KTM_PAY	SUCCESS	CSV_BATCH	2026-11-24 03:44:53.355691	CSV_BATCH	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-77LZV	2026-11-21 11:31:10	STD-2024-021	Kevin Sanjaya	Teknik Elektro	STALL-03	Ayam Geprek Kampus	Jamur Crispy	SNACK	2	8000.00	16000.00	QRIS	SUCCESS	REST_API	2026-11-23 11:57:45.864718	REST_API	BATCH-20261123-manual__task54_integration_20261123_valid.json	BATCH-20261123-manual__task54_integration_20261123	BATCH-20261123-manual__task54_integration_20261123	2026-11-21
TXN-20261121-7BVG4	2026-11-21 09:30:33	STD-2024-017	Yoga Pratama	Teknik Telekomunikasi	STALL-04	Kedai Kopi Mahasiswa	Kentang Goreng	SNACK	1	10000.00	10000.00	KTM_PAY	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-7EUJO	2026-11-21 16:08:37	STD-2024-010	Annisa Permata	Teknik Komputer	STALL-05	Dapur Mbak Sri	Pisang Coklat Crispy	SNACK	1	8000.00	8000.00	KTM_PAY	SUCCESS	CSV_BATCH	2026-11-24 03:44:53.355691	CSV_BATCH	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-7LBG1	2026-11-21 17:10:40	STD-2024-008	Fajar Nugraha	Teknik Elektro	STALL-02	Warung Soto Lamongan	Soto Daging Sapi	FOOD	1	22000.00	22000.00	CASH	SUCCESS	REST_API	2026-11-24 03:44:53.355691	REST_API	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-7S5FL	2026-11-21 18:11:24	STD-2024-007	Putri Maharani	Teknik Komputer	STALL-04	Kedai Kopi Mahasiswa	Kopi Susu Gula Aren	BEVERAGE	4	12000.00	48000.00	KTM_PAY	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-7VL5K	2026-11-21 17:16:04	STD-2024-014	Nabila Azzahra	Teknik Informatika	STALL-04	Kedai Kopi Mahasiswa	Kopi Susu Gula Aren	BEVERAGE	1	12000.00	12000.00	CASH	SUCCESS	CSV_BATCH	2026-11-24 03:44:53.355691	CSV_BATCH	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-8BBM2	2026-11-21 14:17:19	STD-2024-003	Nur Hidayah	Teknik Informatika	STALL-05	Dapur Mbak Sri	Air Mineral	BEVERAGE	1	3000.00	3000.00	KTM_PAY	SUCCESS	REST_API	2026-11-23 11:57:45.864718	REST_API	BATCH-20261123-manual__task54_integration_20261123_valid.json	BATCH-20261123-manual__task54_integration_20261123	BATCH-20261123-manual__task54_integration_20261123	2026-11-21
TXN-20261121-8G6Y0	2026-11-21 13:02:21	STD-2024-017	Yoga Pratama	Teknik Telekomunikasi	STALL-01	Kantin Barokah	Tempe Mendoan	SNACK	2	5000.00	10000.00	CASH	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-8I4ND	2026-11-21 17:36:05	STD-2024-003	Nur Hidayah	Teknik Informatika	STALL-03	Ayam Geprek Kampus	Ayam Geprek Sambal Korek	FOOD	2	15000.00	30000.00	QRIS	SUCCESS	CSV_BATCH	2026-11-24 03:44:53.355691	CSV_BATCH	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-8LOZU	2026-11-21 18:41:26	STD-2024-025	Ilham Pratama	Teknik Komputer	STALL-03	Ayam Geprek Kampus	Ayam Geprek Keju Mozarella	FOOD	1	20000.00	20000.00	KTM_PAY	SUCCESS	REST_API	2026-11-24 03:44:53.355691	REST_API	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-8TDHS	2026-11-21 18:34:09	STD-2024-018	Tiara Andini	Sains Data Terapan	STALL-03	Ayam Geprek Kampus	Es Lemon Tea	BEVERAGE	2	6000.00	12000.00	QRIS	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-8VZAI	2026-11-21 07:52:17	STD-2024-011	Dimas Saputra	Teknik Informatika	STALL-03	Ayam Geprek Kampus	Ayam Geprek Sambal Korek	FOOD	1	15000.00	15000.00	QRIS	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-8ZWSV	2026-11-21 07:17:32	STD-2024-022	Clarissa Olivia	Sains Data Terapan	STALL-01	Kantin Barokah	Nasi Kuning Komplit	FOOD	2	13000.00	26000.00	QRIS	SUCCESS	REST_API	2026-11-24 03:44:53.355691	REST_API	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-960HM	2026-11-21 15:50:09	STD-2024-018	Tiara Andini	Sains Data Terapan	STALL-01	Kantin Barokah	Es Teh Manis	BEVERAGE	1	4000.00	4000.00	CASH	SUCCESS	CSV_BATCH	2026-11-24 03:44:53.355691	CSV_BATCH	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-99RMF	2026-11-21 16:29:28	STD-2024-007	Putri Maharani	Teknik Komputer	STALL-02	Warung Soto Lamongan	Kerupuk Kaleng	SNACK	2	2000.00	4000.00	QRIS	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-9GOHW	2026-11-21 14:02:37	STD-2024-015	Reza Rahardian	Teknik Komputer	STALL-02	Warung Soto Lamongan	Soto Ayam Komplit	FOOD	2	18000.00	36000.00	QRIS	PENDING	REST_API	2026-11-24 03:44:53.355691	REST_API	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-9L33X	2026-11-21 07:45:04	STD-2024-011	Dimas Saputra	Teknik Informatika	STALL-01	Kantin Barokah	Es Teh Manis	BEVERAGE	1	4000.00	4000.00	KTM_PAY	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-9QK9Y	2026-11-21 14:03:48	STD-2024-019	Gilang Ramadhan	Teknik Informatika	STALL-01	Kantin Barokah	Es Teh Manis	BEVERAGE	1	4000.00	4000.00	QRIS	SUCCESS	CSV_BATCH	2026-11-24 03:44:53.355691	CSV_BATCH	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-A4FS5	2026-11-21 11:46:13	STD-2024-007	Putri Maharani	Teknik Komputer	STALL-04	Kedai Kopi Mahasiswa	Kopi Susu Gula Aren	BEVERAGE	3	12000.00	36000.00	KTM_PAY	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-A802T	2026-11-21 07:28:54	STD-2024-011	Dimas Saputra	Teknik Informatika	STALL-03	Ayam Geprek Kampus	Ayam Geprek Sambal Korek	FOOD	2	15000.00	30000.00	KTM_PAY	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-AN8HT	2026-11-21 15:56:13	STD-2024-022	Clarissa Olivia	Sains Data Terapan	STALL-05	Dapur Mbak Sri	Nasi Goreng Spesial	FOOD	1	16000.00	16000.00	QRIS	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-AOOSK	2026-11-21 10:17:44	STD-2024-013	Farhan Maulana	Sains Data Terapan	STALL-01	Kantin Barokah	Nasi Rames Barokah	FOOD	1	15000.00	15000.00	QRIS	SUCCESS	REST_API	2026-11-23 11:57:45.864718	REST_API	BATCH-20261123-manual__task54_integration_20261123_valid.json	BATCH-20261123-manual__task54_integration_20261123	BATCH-20261123-manual__task54_integration_20261123	2026-11-21
TXN-20261121-AUB3B	2026-11-21 09:36:17	STD-2024-007	Putri Maharani	Teknik Komputer	STALL-02	Warung Soto Lamongan	Es Jeruk Peras	BEVERAGE	2	5000.00	10000.00	QRIS	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-AV1ZV	2026-11-21 07:03:17	STD-2024-008	Fajar Nugraha	Teknik Elektro	STALL-01	Kantin Barokah	Nasi Kuning Komplit	FOOD	2	13000.00	26000.00	QRIS	SUCCESS	CSV_BATCH	2026-11-24 03:44:53.355691	CSV_BATCH	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-BMZ2J	2026-11-21 12:58:08	STD-2024-018	Tiara Andini	Sains Data Terapan	STALL-04	Kedai Kopi Mahasiswa	Matcha Latte	BEVERAGE	1	15000.00	15000.00	CASH	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-BON4E	2026-11-21 08:25:58	STD-2024-022	Clarissa Olivia	Sains Data Terapan	STALL-01	Kantin Barokah	Nasi Kuning Komplit	FOOD	1	13000.00	13000.00	CASH	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-BPN1I	2026-11-21 16:16:33	STD-2024-019	Gilang Ramadhan	Teknik Informatika	STALL-04	Kedai Kopi Mahasiswa	Americano Ice	BEVERAGE	1	10000.00	10000.00	KTM_PAY	SUCCESS	CSV_BATCH	2026-11-24 03:44:53.355691	CSV_BATCH	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-BSOQL	2026-11-21 15:22:53	STD-2024-018	Tiara Andini	Sains Data Terapan	STALL-04	Kedai Kopi Mahasiswa	Matcha Latte	BEVERAGE	1	15000.00	15000.00	QRIS	SUCCESS	CSV_BATCH	2026-11-24 03:44:53.355691	CSV_BATCH	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-BUPMO	2026-11-21 07:59:06	STD-2024-017	Yoga Pratama	Teknik Telekomunikasi	STALL-01	Kantin Barokah	Nasi Rames Barokah	FOOD	1	15000.00	15000.00	CASH	SUCCESS	CSV_BATCH	2026-11-24 03:44:53.355691	CSV_BATCH	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-BZWOG	2026-11-21 18:46:56	STD-2024-018	Tiara Andini	Sains Data Terapan	STALL-05	Dapur Mbak Sri	Mie Goreng Jawa	FOOD	1	15000.00	15000.00	QRIS	SUCCESS	CSV_BATCH	2026-11-24 03:44:53.355691	CSV_BATCH	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-CHZSC	2026-11-21 12:38:23	STD-2024-007	Putri Maharani	Teknik Komputer	STALL-04	Kedai Kopi Mahasiswa	Roti Bakar Coklat Keju	SNACK	1	12000.00	12000.00	QRIS	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-CIX8O	2026-11-21 13:38:36	STD-2024-018	Tiara Andini	Sains Data Terapan	STALL-03	Ayam Geprek Kampus	Ayam Geprek Sambal Korek	FOOD	2	15000.00	30000.00	CASH	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-CLUAM	2026-11-21 19:51:17	STD-2024-022	Clarissa Olivia	Sains Data Terapan	STALL-05	Dapur Mbak Sri	Mie Goreng Jawa	FOOD	2	15000.00	30000.00	QRIS	SUCCESS	REST_API	2026-11-23 11:57:45.864718	REST_API	BATCH-20261123-manual__task54_integration_20261123_valid.json	BATCH-20261123-manual__task54_integration_20261123	BATCH-20261123-manual__task54_integration_20261123	2026-11-21
TXN-20261121-DB5PQ	2026-11-21 19:56:29	STD-2024-004	Siti Rahma	Sains Data Terapan	STALL-02	Warung Soto Lamongan	Kerupuk Kaleng	SNACK	1	2000.00	2000.00	CASH	SUCCESS	REST_API	2026-11-23 11:57:45.864718	REST_API	BATCH-20261123-manual__task54_integration_20261123_valid.json	BATCH-20261123-manual__task54_integration_20261123	BATCH-20261123-manual__task54_integration_20261123	2026-11-21
TXN-20261121-DCLGU	2026-11-21 07:16:06	STD-2024-007	Putri Maharani	Teknik Komputer	STALL-04	Kedai Kopi Mahasiswa	Kentang Goreng	SNACK	1	10000.00	10000.00	QRIS	SUCCESS	REST_API	2026-11-24 03:44:53.355691	REST_API	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-DH56K	2026-11-21 11:45:09	STD-2024-005	Budi Santoso	Teknik Elektro	STALL-04	Kedai Kopi Mahasiswa	Americano Ice	BEVERAGE	1	10000.00	10000.00	QRIS	SUCCESS	REST_API	2026-11-23 11:57:45.864718	REST_API	BATCH-20261123-manual__task54_integration_20261123_valid.json	BATCH-20261123-manual__task54_integration_20261123	BATCH-20261123-manual__task54_integration_20261123	2026-11-21
TXN-20261121-DJ1NL	2026-11-21 13:33:37	STD-2024-009	Aditya Wijaya	Sains Data Terapan	STALL-02	Warung Soto Lamongan	Soto Daging Sapi	FOOD	4	22000.00	88000.00	KTM_PAY	SUCCESS	REST_API	2026-11-24 03:44:53.355691	REST_API	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-DLWVZ	2026-11-21 10:54:46	STD-2024-020	Fitri Handayani	Teknik Komputer	STALL-02	Warung Soto Lamongan	Es Jeruk Peras	BEVERAGE	1	5000.00	5000.00	KTM_PAY	SUCCESS	CSV_BATCH	2026-11-24 03:44:53.355691	CSV_BATCH	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-DQ6D2	2026-11-21 13:59:45	STD-2024-011	Dimas Saputra	Teknik Informatika	STALL-01	Kantin Barokah	Tempe Mendoan	SNACK	1	5000.00	5000.00	QRIS	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-DZW0K	2026-11-21 16:34:08	STD-2024-001	Rizky Pratama	Sains Data Terapan	STALL-03	Ayam Geprek Kampus	Es Lemon Tea	BEVERAGE	2	6000.00	12000.00	QRIS	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-EEGM6	2026-11-21 10:07:44	STD-2024-021	Kevin Sanjaya	Teknik Elektro	STALL-01	Kantin Barokah	Es Teh Manis	BEVERAGE	1	4000.00	4000.00	QRIS	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-ELRNT	2026-11-21 17:21:35	STD-2024-001	Rizky Pratama	Sains Data Terapan	STALL-02	Warung Soto Lamongan	Es Jeruk Peras	BEVERAGE	1	5000.00	5000.00	QRIS	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-EM2RH	2026-11-21 10:15:43	STD-2024-016	Maya Anggraini	Teknik Elektro	STALL-02	Warung Soto Lamongan	Soto Ayam Komplit	FOOD	2	18000.00	36000.00	QRIS	SUCCESS	REST_API	2026-11-23 11:57:45.864718	REST_API	BATCH-20261123-manual__task54_integration_20261123_valid.json	BATCH-20261123-manual__task54_integration_20261123	BATCH-20261123-manual__task54_integration_20261123	2026-11-21
TXN-20261121-EN1JP	2026-11-21 15:35:31	STD-2024-012	Intan Nuraini	Teknik Telekomunikasi	STALL-01	Kantin Barokah	Nasi Rames Barokah	FOOD	2	15000.00	30000.00	QRIS	SUCCESS	REST_API	2026-11-23 11:57:45.864718	REST_API	BATCH-20261123-manual__task54_integration_20261123_valid.json	BATCH-20261123-manual__task54_integration_20261123	BATCH-20261123-manual__task54_integration_20261123	2026-11-21
TXN-20261121-ENHGV	2026-11-21 07:01:59	STD-2024-018	Tiara Andini	Sains Data Terapan	STALL-05	Dapur Mbak Sri	Nasi Goreng Spesial	FOOD	3	16000.00	48000.00	QRIS	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-EQ2E1	2026-11-21 14:49:53	STD-2024-001	Rizky Pratama	Sains Data Terapan	STALL-05	Dapur Mbak Sri	Air Mineral	BEVERAGE	1	3000.00	3000.00	QRIS	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-EXP01	2026-11-21 08:00:00	STD-2024-001	Ahmad Fauzan	Sains Data Terapan	STALL-01	Kantin Barokah	Ayam Geprek Sambal Korek	FOOD	2	15000.00	30000.00	QRIS	SUCCESS	REST_API	2026-11-21 15:51:28.519338	REST_API	batch_1.json	BATCH-EXP-001	BATCH-EXP-001	2026-11-21
TXN-20261121-EXP02	2026-11-21 08:15:00	STD-2024-002	Budi Santoso	Teknik Informatika	STALL-02	Dapur Mbak Sri	Es Teh Manis	BEVERAGE	1	5000.00	5000.00	KTM_PAY	SUCCESS	CSV_BATCH	2026-11-21 15:51:28.519338	CSV_BATCH	batch_1.json	BATCH-EXP-001	BATCH-EXP-001	2026-11-21
TXN-20261121-EXP03	2026-11-21 08:35:00	STD-2024-003	Citra Dewi	Teknik Telekomunikasi	STALL-03	Kedai Bu Nanik	Pisang Goreng Keju	SNACK	3	4000.00	12000.00	CASH	SUCCESS	REST_API	2026-11-21 15:53:27.844604	REST_API	batch_2.json	BATCH-EXP-002	BATCH-EXP-002	2026-11-21
TXN-20261121-EXP04	2026-11-21 09:00:00	STD-2024-004	Dian Pratama	Teknik Elektro	STALL-01	Kantin Barokah	Nasi Rawon Daging	FOOD	1	20000.00	20000.00	QRIS	SUCCESS	REST_API	2026-11-21 15:51:28.519338	REST_API	batch_1.json	BATCH-EXP-001	BATCH-EXP-001	2026-11-21
TXN-20261121-EXP06	2026-11-21 09:20:00	STD-2024-006	Fani Rahma	Sains Data Terapan	STALL-03	Kedai Bu Nanik	Tahu Bakso Goreng	SNACK	2	5000.00	10000.00	QRIS	PENDING	KAFKA_STREAM	2026-11-21 15:51:28.519338	KAFKA_STREAM	batch_1.json	BATCH-EXP-001	BATCH-EXP-001	2026-11-21
TXN-20261121-EZ3A2	2026-11-21 08:48:52	STD-2024-019	Gilang Ramadhan	Teknik Informatika	STALL-02	Warung Soto Lamongan	Soto Daging Sapi	FOOD	1	22000.00	22000.00	QRIS	SUCCESS	REST_API	2026-11-23 11:57:45.864718	REST_API	BATCH-20261123-manual__task54_integration_20261123_valid.json	BATCH-20261123-manual__task54_integration_20261123	BATCH-20261123-manual__task54_integration_20261123	2026-11-21
TXN-20261121-F5TRA	2026-11-21 10:45:14	STD-2024-018	Tiara Andini	Sains Data Terapan	STALL-02	Warung Soto Lamongan	Soto Daging Sapi	FOOD	1	22000.00	22000.00	QRIS	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-F8MC5	2026-11-21 17:22:37	STD-2024-024	Alifia Zahra	Teknik Informatika	STALL-01	Kantin Barokah	Nasi Rames Barokah	FOOD	3	15000.00	45000.00	QRIS	SUCCESS	REST_API	2026-11-24 03:44:53.355691	REST_API	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-FD4PN	2026-11-21 14:37:39	STD-2024-005	Budi Santoso	Teknik Elektro	STALL-01	Kantin Barokah	Nasi Rames Barokah	FOOD	1	15000.00	15000.00	CASH	SUCCESS	REST_API	2026-11-24 03:44:53.355691	REST_API	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-FIN3K	2026-11-21 14:48:28	STD-2024-018	Tiara Andini	Sains Data Terapan	STALL-04	Kedai Kopi Mahasiswa	Kentang Goreng	SNACK	3	10000.00	30000.00	QRIS	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-FLQ1N	2026-11-21 08:39:33	STD-2024-004	Siti Rahma	Sains Data Terapan	STALL-04	Kedai Kopi Mahasiswa	Roti Bakar Coklat Keju	SNACK	3	12000.00	36000.00	QRIS	SUCCESS	CSV_BATCH	2026-11-24 03:44:53.355691	CSV_BATCH	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-FVWM5	2026-11-21 07:07:46	STD-2024-022	Clarissa Olivia	Sains Data Terapan	STALL-01	Kantin Barokah	Nasi Kuning Komplit	FOOD	1	13000.00	13000.00	QRIS	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-FW7W3	2026-11-21 09:22:55	STD-2024-003	Nur Hidayah	Teknik Informatika	STALL-03	Ayam Geprek Kampus	Ayam Geprek Sambal Korek	FOOD	1	15000.00	15000.00	KTM_PAY	SUCCESS	REST_API	2026-11-24 03:44:53.355691	REST_API	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-G6Y79	2026-11-21 13:37:38	STD-2024-017	Yoga Pratama	Teknik Telekomunikasi	STALL-05	Dapur Mbak Sri	Mie Goreng Jawa	FOOD	1	15000.00	15000.00	QRIS	PENDING	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-GAES2	2026-11-21 07:20:55	STD-2024-011	Dimas Saputra	Teknik Informatika	STALL-03	Ayam Geprek Kampus	Ayam Geprek Keju Mozarella	FOOD	1	20000.00	20000.00	QRIS	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-GB1LS	2026-11-21 18:52:40	STD-2024-008	Fajar Nugraha	Teknik Elektro	STALL-05	Dapur Mbak Sri	Pisang Coklat Crispy	SNACK	1	8000.00	8000.00	QRIS	SUCCESS	CSV_BATCH	2026-11-24 03:44:53.355691	CSV_BATCH	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-GD3XA	2026-11-21 19:29:52	STD-2024-007	Putri Maharani	Teknik Komputer	STALL-02	Warung Soto Lamongan	Soto Daging Sapi	FOOD	5	22000.00	110000.00	CASH	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-GF1FQ	2026-11-21 09:01:53	STD-2024-018	Tiara Andini	Sains Data Terapan	STALL-03	Ayam Geprek Kampus	Jamur Crispy	SNACK	1	8000.00	8000.00	QRIS	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-GH0HF	2026-11-21 14:49:29	STD-2024-008	Fajar Nugraha	Teknik Elektro	STALL-02	Warung Soto Lamongan	Soto Ayam Komplit	FOOD	1	18000.00	18000.00	KTM_PAY	SUCCESS	REST_API	2026-11-23 11:57:45.864718	REST_API	BATCH-20261123-manual__task54_integration_20261123_valid.json	BATCH-20261123-manual__task54_integration_20261123	BATCH-20261123-manual__task54_integration_20261123	2026-11-21
TXN-20261121-GTESI	2026-11-21 07:10:47	STD-2024-022	Clarissa Olivia	Sains Data Terapan	STALL-03	Ayam Geprek Kampus	Es Lemon Tea	BEVERAGE	3	6000.00	18000.00	KTM_PAY	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-GWZJA	2026-11-21 17:04:06	STD-2024-011	Dimas Saputra	Teknik Informatika	STALL-03	Ayam Geprek Kampus	Ayam Geprek Sambal Korek	FOOD	1	15000.00	15000.00	QRIS	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-GZF03	2026-11-21 17:27:34	STD-2024-015	Reza Rahardian	Teknik Komputer	STALL-01	Kantin Barokah	Nasi Kuning Komplit	FOOD	3	13000.00	39000.00	KTM_PAY	SUCCESS	REST_API	2026-11-24 03:44:53.355691	REST_API	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-H1SZ0	2026-11-21 11:19:41	STD-2024-015	Reza Rahardian	Teknik Komputer	STALL-05	Dapur Mbak Sri	Pisang Coklat Crispy	SNACK	1	8000.00	8000.00	KTM_PAY	SUCCESS	CSV_BATCH	2026-11-24 03:44:53.355691	CSV_BATCH	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-HTEJB	2026-11-21 08:12:31	STD-2024-001	Rizky Pratama	Sains Data Terapan	STALL-02	Warung Soto Lamongan	Soto Ayam Komplit	FOOD	2	18000.00	36000.00	QRIS	SUCCESS	CSV_BATCH	2026-11-24 03:44:53.355691	CSV_BATCH	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-HTMT2	2026-11-21 12:29:48	STD-2024-021	Kevin Sanjaya	Teknik Elektro	STALL-03	Ayam Geprek Kampus	Ayam Geprek Keju Mozarella	FOOD	2	20000.00	40000.00	CASH	SUCCESS	REST_API	2026-11-23 11:57:45.864718	REST_API	BATCH-20261123-manual__task54_integration_20261123_valid.json	BATCH-20261123-manual__task54_integration_20261123	BATCH-20261123-manual__task54_integration_20261123	2026-11-21
TXN-20261121-HU7GQ	2026-11-21 17:11:10	STD-2024-011	Dimas Saputra	Teknik Informatika	STALL-05	Dapur Mbak Sri	Pisang Coklat Crispy	SNACK	1	8000.00	8000.00	KTM_PAY	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-HV5SK	2026-11-21 09:46:02	STD-2024-004	Siti Rahma	Sains Data Terapan	STALL-05	Dapur Mbak Sri	Nasi Goreng Spesial	FOOD	4	16000.00	64000.00	QRIS	SUCCESS	REST_API	2026-11-23 11:57:45.864718	REST_API	BATCH-20261123-manual__task54_integration_20261123_valid.json	BATCH-20261123-manual__task54_integration_20261123	BATCH-20261123-manual__task54_integration_20261123	2026-11-21
TXN-20261121-HYSYC	2026-11-21 08:25:58	STD-2024-022	Clarissa Olivia	Sains Data Terapan	STALL-03	Ayam Geprek Kampus	Ayam Geprek Keju Mozarella	FOOD	2	20000.00	40000.00	QRIS	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-I2XCJ	2026-11-21 08:08:15	STD-2024-017	Yoga Pratama	Teknik Telekomunikasi	STALL-05	Dapur Mbak Sri	Air Mineral	BEVERAGE	2	3000.00	6000.00	QRIS	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-I413J	2026-11-21 13:26:27	STD-2024-007	Putri Maharani	Teknik Komputer	STALL-01	Kantin Barokah	Nasi Rames Barokah	FOOD	1	15000.00	15000.00	QRIS	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-KAL2F	2026-11-21 17:11:39	STD-2024-006	Dewi Lestari	Teknik Telekomunikasi	STALL-03	Ayam Geprek Kampus	Ayam Geprek Keju Mozarella	FOOD	1	20000.00	20000.00	KTM_PAY	SUCCESS	CSV_BATCH	2026-11-24 03:44:53.355691	CSV_BATCH	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-KD262	2026-11-21 12:42:37	STD-2024-015	Reza Rahardian	Teknik Komputer	STALL-04	Kedai Kopi Mahasiswa	Kentang Goreng	SNACK	3	10000.00	30000.00	QRIS	SUCCESS	REST_API	2026-11-23 11:57:45.864718	REST_API	BATCH-20261123-manual__task54_integration_20261123_valid.json	BATCH-20261123-manual__task54_integration_20261123	BATCH-20261123-manual__task54_integration_20261123	2026-11-21
TXN-20261121-KDOD9	2026-11-21 09:00:25	STD-2024-011	Dimas Saputra	Teknik Informatika	STALL-03	Ayam Geprek Kampus	Jamur Crispy	SNACK	2	8000.00	16000.00	CASH	SUCCESS	REST_API	2026-11-24 03:44:53.355691	REST_API	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-KE72P	2026-11-21 09:06:30	STD-2024-007	Putri Maharani	Teknik Komputer	STALL-01	Kantin Barokah	Tempe Mendoan	SNACK	1	5000.00	5000.00	QRIS	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-KU3YK	2026-11-21 15:48:57	STD-2024-011	Dimas Saputra	Teknik Informatika	STALL-01	Kantin Barokah	Nasi Rames Barokah	FOOD	1	15000.00	15000.00	KTM_PAY	SUCCESS	CSV_BATCH	2026-11-24 03:44:53.355691	CSV_BATCH	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-L7X18	2026-11-21 16:31:37	STD-2024-025	Ilham Pratama	Teknik Komputer	STALL-05	Dapur Mbak Sri	Pisang Coklat Crispy	SNACK	1	8000.00	8000.00	KTM_PAY	SUCCESS	REST_API	2026-11-23 11:57:45.864718	REST_API	BATCH-20261123-manual__task54_integration_20261123_valid.json	BATCH-20261123-manual__task54_integration_20261123	BATCH-20261123-manual__task54_integration_20261123	2026-11-21
TXN-20261121-L9FBN	2026-11-21 07:27:43	STD-2024-022	Clarissa Olivia	Sains Data Terapan	STALL-05	Dapur Mbak Sri	Air Mineral	BEVERAGE	2	3000.00	6000.00	QRIS	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-LBSY0	2026-11-21 08:21:53	STD-2024-009	Aditya Wijaya	Sains Data Terapan	STALL-03	Ayam Geprek Kampus	Ayam Geprek Keju Mozarella	FOOD	1	20000.00	20000.00	BANK_TRANSFER	SUCCESS	REST_API	2026-11-24 03:44:53.355691	REST_API	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-LDIWV	2026-11-21 19:24:01	STD-2024-017	Yoga Pratama	Teknik Telekomunikasi	STALL-03	Ayam Geprek Kampus	Ayam Geprek Sambal Korek	FOOD	1	15000.00	15000.00	QRIS	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-LMGNC	2026-11-21 11:49:08	STD-2024-011	Dimas Saputra	Teknik Informatika	STALL-01	Kantin Barokah	Nasi Rames Barokah	FOOD	2	15000.00	30000.00	KTM_PAY	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-MJUJK	2026-11-21 07:00:35	STD-2024-022	Clarissa Olivia	Sains Data Terapan	STALL-04	Kedai Kopi Mahasiswa	Kopi Susu Gula Aren	BEVERAGE	2	12000.00	24000.00	QRIS	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-MN2NO	2026-11-21 14:56:04	STD-2024-021	Kevin Sanjaya	Teknik Elektro	STALL-01	Kantin Barokah	Es Teh Manis	BEVERAGE	1	4000.00	4000.00	KTM_PAY	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-MPAQH	2026-11-21 08:01:19	STD-2024-010	Annisa Permata	Teknik Komputer	STALL-01	Kantin Barokah	Tempe Mendoan	SNACK	1	5000.00	5000.00	KTM_PAY	PENDING	REST_API	2026-11-23 11:57:45.864718	REST_API	BATCH-20261123-manual__task54_integration_20261123_valid.json	BATCH-20261123-manual__task54_integration_20261123	BATCH-20261123-manual__task54_integration_20261123	2026-11-21
TXN-20261121-MRMG9	2026-11-21 13:53:46	STD-2024-022	Clarissa Olivia	Sains Data Terapan	STALL-02	Warung Soto Lamongan	Kerupuk Kaleng	SNACK	1	2000.00	2000.00	CASH	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-MZC3N	2026-11-21 07:56:52	STD-2024-024	Alifia Zahra	Teknik Informatika	STALL-01	Kantin Barokah	Tempe Mendoan	SNACK	1	5000.00	5000.00	CASH	SUCCESS	REST_API	2026-11-23 11:57:45.864718	REST_API	BATCH-20261123-manual__task54_integration_20261123_valid.json	BATCH-20261123-manual__task54_integration_20261123	BATCH-20261123-manual__task54_integration_20261123	2026-11-21
TXN-20261121-N0CXD	2026-11-21 14:19:08	STD-2024-017	Yoga Pratama	Teknik Telekomunikasi	STALL-01	Kantin Barokah	Nasi Rames Barokah	FOOD	1	15000.00	15000.00	CASH	SUCCESS	REST_API	2026-11-23 11:57:45.864718	REST_API	BATCH-20261123-manual__task54_integration_20261123_valid.json	BATCH-20261123-manual__task54_integration_20261123	BATCH-20261123-manual__task54_integration_20261123	2026-11-21
TXN-20261121-N33F1	2026-11-21 13:57:48	STD-2024-016	Maya Anggraini	Teknik Elektro	STALL-01	Kantin Barokah	Nasi Rames Barokah	FOOD	3	15000.00	45000.00	QRIS	SUCCESS	CSV_BATCH	2026-11-24 03:44:53.355691	CSV_BATCH	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-N55AI	2026-11-21 08:52:25	STD-2024-007	Putri Maharani	Teknik Komputer	STALL-04	Kedai Kopi Mahasiswa	Kopi Susu Gula Aren	BEVERAGE	1	12000.00	12000.00	KTM_PAY	SUCCESS	REST_API	2026-11-24 03:44:53.355691	REST_API	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-N79HD	2026-11-21 18:01:35	STD-2024-019	Gilang Ramadhan	Teknik Informatika	STALL-04	Kedai Kopi Mahasiswa	Kopi Susu Gula Aren	BEVERAGE	3	12000.00	36000.00	CASH	SUCCESS	REST_API	2026-11-24 03:44:53.355691	REST_API	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-I7KC6	2026-11-21 08:35:13	STD-2024-015	Reza Rahardian	Teknik Komputer	STALL-04	Kedai Kopi Mahasiswa	Kentang Goreng	SNACK	1	10000.00	10000.00	QRIS	SUCCESS	CSV_BATCH	2026-11-24 03:44:53.355691	CSV_BATCH	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-LOA32	2026-11-21 09:12:25	STD-2024-017	Yoga Pratama	Teknik Telekomunikasi	STALL-02	Warung Soto Lamongan	Es Jeruk Peras	BEVERAGE	1	5000.00	5000.00	QRIS	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-NH1UM	2026-11-21 15:28:27	STD-2024-018	Tiara Andini	Sains Data Terapan	STALL-03	Ayam Geprek Kampus	Ayam Geprek Sambal Korek	FOOD	1	15000.00	15000.00	QRIS	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-NHA45	2026-11-21 11:57:15	STD-2024-011	Dimas Saputra	Teknik Informatika	STALL-05	Dapur Mbak Sri	Mie Goreng Jawa	FOOD	3	15000.00	45000.00	CASH	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-NIOET	2026-11-21 17:13:31	STD-2024-011	Dimas Saputra	Teknik Informatika	STALL-05	Dapur Mbak Sri	Jus Alpukat	BEVERAGE	1	10000.00	10000.00	QRIS	SUCCESS	CSV_BATCH	2026-11-24 03:44:53.355691	CSV_BATCH	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-NL7QX	2026-11-21 17:32:43	STD-2024-009	Aditya Wijaya	Sains Data Terapan	STALL-05	Dapur Mbak Sri	Jus Alpukat	BEVERAGE	2	10000.00	20000.00	QRIS	SUCCESS	CSV_BATCH	2026-11-24 03:44:53.355691	CSV_BATCH	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-NYTY0	2026-11-21 07:38:35	STD-2024-010	Annisa Permata	Teknik Komputer	STALL-02	Warung Soto Lamongan	Kerupuk Kaleng	SNACK	1	2000.00	2000.00	KTM_PAY	SUCCESS	REST_API	2026-11-23 11:57:45.864718	REST_API	BATCH-20261123-manual__task54_integration_20261123_valid.json	BATCH-20261123-manual__task54_integration_20261123	BATCH-20261123-manual__task54_integration_20261123	2026-11-21
TXN-20261121-O1GAL	2026-11-21 15:33:03	STD-2024-024	Alifia Zahra	Teknik Informatika	STALL-05	Dapur Mbak Sri	Air Mineral	BEVERAGE	2	3000.00	6000.00	BANK_TRANSFER	SUCCESS	REST_API	2026-11-23 11:57:45.864718	REST_API	BATCH-20261123-manual__task54_integration_20261123_valid.json	BATCH-20261123-manual__task54_integration_20261123	BATCH-20261123-manual__task54_integration_20261123	2026-11-21
TXN-20261121-O7BW4	2026-11-21 08:37:42	STD-2024-018	Tiara Andini	Sains Data Terapan	STALL-03	Ayam Geprek Kampus	Ayam Geprek Sambal Korek	FOOD	2	15000.00	30000.00	KTM_PAY	SUCCESS	REST_API	2026-11-23 11:57:45.864718	REST_API	BATCH-20261123-manual__task54_integration_20261123_valid.json	BATCH-20261123-manual__task54_integration_20261123	BATCH-20261123-manual__task54_integration_20261123	2026-11-21
TXN-20261121-OI541	2026-11-21 08:10:37	STD-2024-018	Tiara Andini	Sains Data Terapan	STALL-01	Kantin Barokah	Tempe Mendoan	SNACK	1	5000.00	5000.00	CASH	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-P2W3W	2026-11-21 16:46:10	STD-2024-018	Tiara Andini	Sains Data Terapan	STALL-05	Dapur Mbak Sri	Pisang Coklat Crispy	SNACK	1	8000.00	8000.00	CASH	PENDING	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-P7X9L	2026-11-21 14:34:40	STD-2024-023	Hendra Kurniawan	Teknik Telekomunikasi	STALL-05	Dapur Mbak Sri	Nasi Goreng Spesial	FOOD	3	16000.00	48000.00	CASH	SUCCESS	CSV_BATCH	2026-11-24 03:44:53.355691	CSV_BATCH	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-PRO0K	2026-11-21 13:05:29	STD-2024-003	Nur Hidayah	Teknik Informatika	STALL-02	Warung Soto Lamongan	Soto Ayam Komplit	FOOD	1	18000.00	18000.00	QRIS	SUCCESS	CSV_BATCH	2026-11-24 03:44:53.355691	CSV_BATCH	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-PXW6A	2026-11-21 09:36:51	STD-2024-021	Kevin Sanjaya	Teknik Elektro	STALL-03	Ayam Geprek Kampus	Es Lemon Tea	BEVERAGE	3	6000.00	18000.00	CASH	SUCCESS	REST_API	2026-11-24 03:44:53.355691	REST_API	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-Q0CL7	2026-11-21 09:21:38	STD-2024-018	Tiara Andini	Sains Data Terapan	STALL-05	Dapur Mbak Sri	Mie Goreng Jawa	FOOD	1	15000.00	15000.00	QRIS	SUCCESS	CSV_BATCH	2026-11-24 03:44:53.355691	CSV_BATCH	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-Q76HO	2026-11-21 18:44:24	STD-2024-011	Dimas Saputra	Teknik Informatika	STALL-03	Ayam Geprek Kampus	Es Lemon Tea	BEVERAGE	2	6000.00	12000.00	KTM_PAY	PENDING	REST_API	2026-11-24 03:44:53.355691	REST_API	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-QF7HS	2026-11-21 09:04:30	STD-2024-001	Rizky Pratama	Sains Data Terapan	STALL-01	Kantin Barokah	Es Teh Manis	BEVERAGE	1	4000.00	4000.00	QRIS	PENDING	CSV_BATCH	2026-11-24 03:44:53.355691	CSV_BATCH	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-QHMVW	2026-11-21 13:46:27	STD-2024-012	Intan Nuraini	Teknik Telekomunikasi	STALL-01	Kantin Barokah	Nasi Kuning Komplit	FOOD	1	13000.00	13000.00	CASH	SUCCESS	REST_API	2026-11-24 03:44:53.355691	REST_API	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-LOM4F	2026-11-21 19:48:14	STD-2024-013	Farhan Maulana	Sains Data Terapan	STALL-04	Kedai Kopi Mahasiswa	Kopi Susu Gula Aren	BEVERAGE	1	12000.00	12000.00	QRIS	SUCCESS	REST_API	2026-11-23 11:57:45.864718	REST_API	BATCH-20261123-manual__task54_integration_20261123_valid.json	BATCH-20261123-manual__task54_integration_20261123	BATCH-20261123-manual__task54_integration_20261123	2026-11-21
TXN-20261121-LW5QT	2026-11-21 12:48:31	STD-2024-018	Tiara Andini	Sains Data Terapan	STALL-05	Dapur Mbak Sri	Air Mineral	BEVERAGE	3	3000.00	9000.00	QRIS	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-LYE16	2026-11-21 07:03:55	STD-2024-022	Clarissa Olivia	Sains Data Terapan	STALL-04	Kedai Kopi Mahasiswa	Matcha Latte	BEVERAGE	3	15000.00	45000.00	KTM_PAY	SUCCESS	CSV_BATCH	2026-11-24 03:44:53.355691	CSV_BATCH	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-M0I8W	2026-11-21 18:19:33	STD-2024-004	Siti Rahma	Sains Data Terapan	STALL-02	Warung Soto Lamongan	Soto Daging Sapi	FOOD	2	22000.00	44000.00	QRIS	SUCCESS	REST_API	2026-11-23 11:57:45.864718	REST_API	BATCH-20261123-manual__task54_integration_20261123_valid.json	BATCH-20261123-manual__task54_integration_20261123	BATCH-20261123-manual__task54_integration_20261123	2026-11-21
TXN-20261121-M2PO0	2026-11-21 19:33:38	STD-2024-001	Rizky Pratama	Sains Data Terapan	STALL-01	Kantin Barokah	Nasi Rames Barokah	FOOD	2	15000.00	30000.00	BANK_TRANSFER	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-MAVBE	2026-11-21 18:38:26	STD-2024-001	Rizky Pratama	Sains Data Terapan	STALL-03	Ayam Geprek Kampus	Ayam Geprek Sambal Korek	FOOD	1	15000.00	15000.00	KTM_PAY	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-MGANM	2026-11-21 08:11:37	STD-2024-022	Clarissa Olivia	Sains Data Terapan	STALL-02	Warung Soto Lamongan	Es Jeruk Peras	BEVERAGE	2	5000.00	10000.00	QRIS	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-I7OTA	2026-11-21 11:29:23	STD-2024-012	Intan Nuraini	Teknik Telekomunikasi	STALL-04	Kedai Kopi Mahasiswa	Americano Ice	BEVERAGE	2	10000.00	20000.00	QRIS	SUCCESS	REST_API	2026-11-23 11:57:45.864718	REST_API	BATCH-20261123-manual__task54_integration_20261123_valid.json	BATCH-20261123-manual__task54_integration_20261123	BATCH-20261123-manual__task54_integration_20261123	2026-11-21
TXN-20261121-IWNXX	2026-11-21 12:32:25	STD-2024-011	Dimas Saputra	Teknik Informatika	STALL-01	Kantin Barokah	Nasi Rames Barokah	FOOD	1	15000.00	15000.00	QRIS	SUCCESS	CSV_BATCH	2026-11-24 03:44:53.355691	CSV_BATCH	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-IWSRM	2026-11-21 12:28:57	STD-2024-004	Siti Rahma	Sains Data Terapan	STALL-01	Kantin Barokah	Nasi Kuning Komplit	FOOD	1	13000.00	13000.00	QRIS	SUCCESS	REST_API	2026-11-23 11:57:45.864718	REST_API	BATCH-20261123-manual__task54_integration_20261123_valid.json	BATCH-20261123-manual__task54_integration_20261123	BATCH-20261123-manual__task54_integration_20261123	2026-11-21
TXN-20261121-J3RH2	2026-11-21 13:10:39	STD-2024-022	Clarissa Olivia	Sains Data Terapan	STALL-01	Kantin Barokah	Nasi Rames Barokah	FOOD	4	15000.00	60000.00	QRIS	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-JR1SA	2026-11-21 08:33:05	STD-2024-014	Nabila Azzahra	Teknik Informatika	STALL-03	Ayam Geprek Kampus	Jamur Crispy	SNACK	1	8000.00	8000.00	KTM_PAY	SUCCESS	REST_API	2026-11-23 11:57:45.864718	REST_API	BATCH-20261123-manual__task54_integration_20261123_valid.json	BATCH-20261123-manual__task54_integration_20261123	BATCH-20261123-manual__task54_integration_20261123	2026-11-21
TXN-20261121-JTM3B	2026-11-21 19:07:17	STD-2024-014	Nabila Azzahra	Teknik Informatika	STALL-03	Ayam Geprek Kampus	Es Lemon Tea	BEVERAGE	1	6000.00	6000.00	CASH	SUCCESS	CSV_BATCH	2026-11-24 03:44:53.355691	CSV_BATCH	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-JZWWC	2026-11-21 16:12:05	STD-2024-007	Putri Maharani	Teknik Komputer	STALL-01	Kantin Barokah	Nasi Rames Barokah	FOOD	3	15000.00	45000.00	QRIS	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-K4NIS	2026-11-21 16:05:38	STD-2024-018	Tiara Andini	Sains Data Terapan	STALL-02	Warung Soto Lamongan	Soto Ayam Komplit	FOOD	2	18000.00	36000.00	KTM_PAY	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-QO8HJ	2026-11-21 18:06:26	STD-2024-001	Rizky Pratama	Sains Data Terapan	STALL-03	Ayam Geprek Kampus	Ayam Geprek Sambal Korek	FOOD	1	15000.00	15000.00	KTM_PAY	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-R15OG	2026-11-21 19:35:34	STD-2024-011	Dimas Saputra	Teknik Informatika	STALL-03	Ayam Geprek Kampus	Ayam Geprek Sambal Korek	FOOD	1	15000.00	15000.00	QRIS	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-R6YKL	2026-11-21 08:29:25	STD-2024-019	Gilang Ramadhan	Teknik Informatika	STALL-04	Kedai Kopi Mahasiswa	Kopi Susu Gula Aren	BEVERAGE	1	12000.00	12000.00	KTM_PAY	SUCCESS	CSV_BATCH	2026-11-24 03:44:53.355691	CSV_BATCH	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-R94WP	2026-11-21 18:53:42	STD-2024-007	Putri Maharani	Teknik Komputer	STALL-01	Kantin Barokah	Es Teh Manis	BEVERAGE	3	4000.00	12000.00	QRIS	PENDING	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-R9K34	2026-11-21 12:58:04	STD-2024-018	Tiara Andini	Sains Data Terapan	STALL-04	Kedai Kopi Mahasiswa	Americano Ice	BEVERAGE	2	10000.00	20000.00	KTM_PAY	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-RJ2B6	2026-11-21 19:18:54	STD-2024-008	Fajar Nugraha	Teknik Elektro	STALL-01	Kantin Barokah	Nasi Rames Barokah	FOOD	2	15000.00	30000.00	QRIS	SUCCESS	CSV_BATCH	2026-11-24 03:44:53.355691	CSV_BATCH	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-RTBR9	2026-11-21 07:44:36	STD-2024-012	Intan Nuraini	Teknik Telekomunikasi	STALL-03	Ayam Geprek Kampus	Ayam Geprek Sambal Korek	FOOD	1	15000.00	15000.00	QRIS	SUCCESS	REST_API	2026-11-24 03:44:53.355691	REST_API	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-RV7QN	2026-11-21 14:46:17	STD-2024-021	Kevin Sanjaya	Teknik Elektro	STALL-05	Dapur Mbak Sri	Air Mineral	BEVERAGE	1	3000.00	3000.00	QRIS	SUCCESS	REST_API	2026-11-24 03:44:53.355691	REST_API	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-RYJAJ	2026-11-21 08:24:54	STD-2024-006	Dewi Lestari	Teknik Telekomunikasi	STALL-02	Warung Soto Lamongan	Soto Daging Sapi	FOOD	2	22000.00	44000.00	KTM_PAY	SUCCESS	REST_API	2026-11-23 11:57:45.864718	REST_API	BATCH-20261123-manual__task54_integration_20261123_valid.json	BATCH-20261123-manual__task54_integration_20261123	BATCH-20261123-manual__task54_integration_20261123	2026-11-21
TXN-20261121-SD42I	2026-11-21 10:52:08	STD-2024-010	Annisa Permata	Teknik Komputer	STALL-05	Dapur Mbak Sri	Air Mineral	BEVERAGE	2	3000.00	6000.00	QRIS	SUCCESS	REST_API	2026-11-24 03:44:53.355691	REST_API	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-SGGPT	2026-11-21 10:55:02	STD-2024-001	Rizky Pratama	Sains Data Terapan	STALL-01	Kantin Barokah	Nasi Rames Barokah	FOOD	2	15000.00	30000.00	KTM_PAY	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-SI340	2026-11-21 09:13:59	STD-2024-017	Yoga Pratama	Teknik Telekomunikasi	STALL-04	Kedai Kopi Mahasiswa	Matcha Latte	BEVERAGE	1	15000.00	15000.00	QRIS	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-SK4VE	2026-11-21 16:39:45	STD-2024-021	Kevin Sanjaya	Teknik Elektro	STALL-02	Warung Soto Lamongan	Soto Ayam Komplit	FOOD	1	18000.00	18000.00	KTM_PAY	SUCCESS	CSV_BATCH	2026-11-24 03:44:53.355691	CSV_BATCH	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-SRN24	2026-11-21 12:40:40	STD-2024-022	Clarissa Olivia	Sains Data Terapan	STALL-02	Warung Soto Lamongan	Soto Ayam Komplit	FOOD	3	18000.00	54000.00	QRIS	SUCCESS	CSV_BATCH	2026-11-24 03:44:53.355691	CSV_BATCH	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-T0F34	2026-11-21 15:50:45	STD-2024-018	Tiara Andini	Sains Data Terapan	STALL-03	Ayam Geprek Kampus	Ayam Geprek Keju Mozarella	FOOD	1	20000.00	20000.00	CASH	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-T4RRA	2026-11-21 17:14:29	STD-2024-018	Tiara Andini	Sains Data Terapan	STALL-04	Kedai Kopi Mahasiswa	Kentang Goreng	SNACK	1	10000.00	10000.00	KTM_PAY	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-T9PR1	2026-11-21 12:44:15	STD-2024-001	Rizky Pratama	Sains Data Terapan	STALL-05	Dapur Mbak Sri	Mie Goreng Jawa	FOOD	1	15000.00	15000.00	KTM_PAY	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-TEGB8	2026-11-21 15:59:58	STD-2024-018	Tiara Andini	Sains Data Terapan	STALL-05	Dapur Mbak Sri	Pisang Coklat Crispy	SNACK	1	8000.00	8000.00	QRIS	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-TFVEP	2026-11-21 17:52:41	STD-2024-024	Alifia Zahra	Teknik Informatika	STALL-01	Kantin Barokah	Es Teh Manis	BEVERAGE	1	4000.00	4000.00	QRIS	SUCCESS	REST_API	2026-11-23 11:57:45.864718	REST_API	BATCH-20261123-manual__task54_integration_20261123_valid.json	BATCH-20261123-manual__task54_integration_20261123	BATCH-20261123-manual__task54_integration_20261123	2026-11-21
TXN-20261121-TPY39	2026-11-21 12:57:51	STD-2024-021	Kevin Sanjaya	Teknik Elektro	STALL-03	Ayam Geprek Kampus	Jamur Crispy	SNACK	2	8000.00	16000.00	QRIS	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-TS3VG	2026-11-21 14:46:35	STD-2024-021	Kevin Sanjaya	Teknik Elektro	STALL-05	Dapur Mbak Sri	Mie Goreng Jawa	FOOD	1	15000.00	15000.00	QRIS	SUCCESS	CSV_BATCH	2026-11-24 03:44:53.355691	CSV_BATCH	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-U4W4M	2026-11-21 13:21:55	STD-2024-022	Clarissa Olivia	Sains Data Terapan	STALL-02	Warung Soto Lamongan	Kerupuk Kaleng	SNACK	1	2000.00	2000.00	KTM_PAY	SUCCESS	REST_API	2026-11-24 03:44:53.355691	REST_API	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-U6G37	2026-11-21 09:10:51	STD-2024-005	Budi Santoso	Teknik Elektro	STALL-04	Kedai Kopi Mahasiswa	Kentang Goreng	SNACK	1	10000.00	10000.00	BANK_TRANSFER	SUCCESS	REST_API	2026-11-23 11:57:45.864718	REST_API	BATCH-20261123-manual__task54_integration_20261123_valid.json	BATCH-20261123-manual__task54_integration_20261123	BATCH-20261123-manual__task54_integration_20261123	2026-11-21
TXN-20261121-UBTZ4	2026-11-21 10:33:08	STD-2024-007	Putri Maharani	Teknik Komputer	STALL-05	Dapur Mbak Sri	Pisang Coklat Crispy	SNACK	1	8000.00	8000.00	KTM_PAY	SUCCESS	REST_API	2026-11-23 11:57:45.864718	REST_API	BATCH-20261123-manual__task54_integration_20261123_valid.json	BATCH-20261123-manual__task54_integration_20261123	BATCH-20261123-manual__task54_integration_20261123	2026-11-21
TXN-20261121-UGWQA	2026-11-21 12:22:46	STD-2024-011	Dimas Saputra	Teknik Informatika	STALL-02	Warung Soto Lamongan	Kerupuk Kaleng	SNACK	1	2000.00	2000.00	CASH	SUCCESS	CSV_BATCH	2026-11-24 03:44:53.355691	CSV_BATCH	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-UH9DF	2026-11-21 12:33:03	STD-2024-020	Fitri Handayani	Teknik Komputer	STALL-05	Dapur Mbak Sri	Pisang Coklat Crispy	SNACK	4	8000.00	32000.00	QRIS	SUCCESS	CSV_BATCH	2026-11-24 03:44:53.355691	CSV_BATCH	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-UHDLI	2026-11-21 08:07:08	STD-2024-021	Kevin Sanjaya	Teknik Elektro	STALL-02	Warung Soto Lamongan	Soto Ayam Komplit	FOOD	1	18000.00	18000.00	KTM_PAY	SUCCESS	REST_API	2026-11-24 03:44:53.355691	REST_API	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-UHPGC	2026-11-21 10:18:21	STD-2024-010	Annisa Permata	Teknik Komputer	STALL-03	Ayam Geprek Kampus	Ayam Geprek Sambal Korek	FOOD	1	15000.00	15000.00	CASH	SUCCESS	CSV_BATCH	2026-11-24 03:44:53.355691	CSV_BATCH	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-UXX1C	2026-11-21 08:12:32	STD-2024-011	Dimas Saputra	Teknik Informatika	STALL-03	Ayam Geprek Kampus	Es Lemon Tea	BEVERAGE	1	6000.00	6000.00	QRIS	PENDING	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-V8JII	2026-11-21 09:17:51	STD-2024-015	Reza Rahardian	Teknik Komputer	STALL-04	Kedai Kopi Mahasiswa	Matcha Latte	BEVERAGE	2	15000.00	30000.00	QRIS	PENDING	REST_API	2026-11-24 03:44:53.355691	REST_API	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-V9CTI	2026-11-21 11:19:41	STD-2024-018	Tiara Andini	Sains Data Terapan	STALL-02	Warung Soto Lamongan	Soto Daging Sapi	FOOD	1	22000.00	22000.00	CASH	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-VMNAV	2026-11-21 10:00:30	STD-2024-021	Kevin Sanjaya	Teknik Elektro	STALL-01	Kantin Barokah	Tempe Mendoan	SNACK	1	5000.00	5000.00	QRIS	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-W4DM0	2026-11-21 07:15:17	STD-2024-021	Kevin Sanjaya	Teknik Elektro	STALL-02	Warung Soto Lamongan	Soto Daging Sapi	FOOD	1	22000.00	22000.00	BANK_TRANSFER	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-W4JIA	2026-11-21 10:13:03	STD-2024-006	Dewi Lestari	Teknik Telekomunikasi	STALL-02	Warung Soto Lamongan	Es Jeruk Peras	BEVERAGE	1	5000.00	5000.00	QRIS	SUCCESS	REST_API	2026-11-23 11:57:45.864718	REST_API	BATCH-20261123-manual__task54_integration_20261123_valid.json	BATCH-20261123-manual__task54_integration_20261123	BATCH-20261123-manual__task54_integration_20261123	2026-11-21
TXN-20261121-W7T2W	2026-11-21 15:01:34	STD-2024-023	Hendra Kurniawan	Teknik Telekomunikasi	STALL-02	Warung Soto Lamongan	Es Jeruk Peras	BEVERAGE	1	5000.00	5000.00	QRIS	SUCCESS	REST_API	2026-11-23 11:57:45.864718	REST_API	BATCH-20261123-manual__task54_integration_20261123_valid.json	BATCH-20261123-manual__task54_integration_20261123	BATCH-20261123-manual__task54_integration_20261123	2026-11-21
TXN-20261121-WOQTG	2026-11-21 11:15:39	STD-2024-021	Kevin Sanjaya	Teknik Elektro	STALL-03	Ayam Geprek Kampus	Jamur Crispy	SNACK	1	8000.00	8000.00	KTM_PAY	SUCCESS	CSV_BATCH	2026-11-24 03:44:53.355691	CSV_BATCH	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-WQ8D9	2026-11-21 16:03:25	STD-2024-017	Yoga Pratama	Teknik Telekomunikasi	STALL-02	Warung Soto Lamongan	Kerupuk Kaleng	SNACK	2	2000.00	4000.00	KTM_PAY	SUCCESS	REST_API	2026-11-24 03:44:53.355691	REST_API	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-WXPKY	2026-11-21 13:03:07	STD-2024-007	Putri Maharani	Teknik Komputer	STALL-01	Kantin Barokah	Es Teh Manis	BEVERAGE	1	4000.00	4000.00	CASH	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-X2MV4	2026-11-21 12:20:57	STD-2024-013	Farhan Maulana	Sains Data Terapan	STALL-03	Ayam Geprek Kampus	Jamur Crispy	SNACK	2	8000.00	16000.00	QRIS	SUCCESS	REST_API	2026-11-24 03:44:53.355691	REST_API	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-X2O6V	2026-11-21 07:54:01	STD-2024-021	Kevin Sanjaya	Teknik Elektro	STALL-01	Kantin Barokah	Nasi Rames Barokah	FOOD	2	15000.00	30000.00	QRIS	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-X5DA9	2026-11-21 18:25:24	STD-2024-015	Reza Rahardian	Teknik Komputer	STALL-04	Kedai Kopi Mahasiswa	Matcha Latte	BEVERAGE	2	15000.00	30000.00	KTM_PAY	SUCCESS	REST_API	2026-11-23 11:57:45.864718	REST_API	BATCH-20261123-manual__task54_integration_20261123_valid.json	BATCH-20261123-manual__task54_integration_20261123	BATCH-20261123-manual__task54_integration_20261123	2026-11-21
TXN-20261121-X5E4R	2026-11-21 14:24:43	STD-2024-005	Budi Santoso	Teknik Elektro	STALL-02	Warung Soto Lamongan	Soto Daging Sapi	FOOD	1	22000.00	22000.00	QRIS	SUCCESS	REST_API	2026-11-24 03:44:53.355691	REST_API	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-XR9Q2	2026-11-21 10:00:14	STD-2024-007	Putri Maharani	Teknik Komputer	STALL-02	Warung Soto Lamongan	Soto Daging Sapi	FOOD	1	22000.00	22000.00	KTM_PAY	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-Y8W92	2026-11-21 11:20:29	STD-2024-011	Dimas Saputra	Teknik Informatika	STALL-02	Warung Soto Lamongan	Es Jeruk Peras	BEVERAGE	1	5000.00	5000.00	KTM_PAY	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-YC9V8	2026-11-21 17:38:24	STD-2024-002	Ahmad Fauzan	Teknik Informatika	STALL-01	Kantin Barokah	Nasi Rames Barokah	FOOD	1	15000.00	15000.00	KTM_PAY	SUCCESS	REST_API	2026-11-24 03:44:53.355691	REST_API	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-YCDXA	2026-11-21 19:46:49	STD-2024-001	Rizky Pratama	Sains Data Terapan	STALL-05	Dapur Mbak Sri	Jus Alpukat	BEVERAGE	2	10000.00	20000.00	QRIS	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-YGBBQ	2026-11-21 18:06:57	STD-2024-021	Kevin Sanjaya	Teknik Elektro	STALL-03	Ayam Geprek Kampus	Jamur Crispy	SNACK	1	8000.00	8000.00	KTM_PAY	SUCCESS	REST_API	2026-11-24 03:44:53.355691	REST_API	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-YGFHS	2026-11-21 14:54:30	STD-2024-002	Ahmad Fauzan	Teknik Informatika	STALL-03	Ayam Geprek Kampus	Es Lemon Tea	BEVERAGE	1	6000.00	6000.00	KTM_PAY	SUCCESS	REST_API	2026-11-23 11:57:45.864718	REST_API	BATCH-20261123-manual__task54_integration_20261123_valid.json	BATCH-20261123-manual__task54_integration_20261123	BATCH-20261123-manual__task54_integration_20261123	2026-11-21
TXN-20261121-YNR3A	2026-11-21 14:12:20	STD-2024-018	Tiara Andini	Sains Data Terapan	STALL-02	Warung Soto Lamongan	Es Jeruk Peras	BEVERAGE	1	5000.00	5000.00	CASH	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-YY231	2026-11-21 11:28:34	STD-2024-022	Clarissa Olivia	Sains Data Terapan	STALL-04	Kedai Kopi Mahasiswa	Americano Ice	BEVERAGE	1	10000.00	10000.00	KTM_PAY	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-ZE1FI	2026-11-21 11:42:47	STD-2024-012	Intan Nuraini	Teknik Telekomunikasi	STALL-03	Ayam Geprek Kampus	Es Lemon Tea	BEVERAGE	2	6000.00	12000.00	QRIS	SUCCESS	CSV_BATCH	2026-11-24 03:44:53.355691	CSV_BATCH	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-ZHT15	2026-11-21 19:26:22	STD-2024-011	Dimas Saputra	Teknik Informatika	STALL-04	Kedai Kopi Mahasiswa	Americano Ice	BEVERAGE	1	10000.00	10000.00	QRIS	SUCCESS	KAFKA_STREAM	2026-11-24 03:44:53.355691	KAFKA_STREAM	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-ZIBMH	2026-11-21 13:40:09	STD-2024-002	Ahmad Fauzan	Teknik Informatika	STALL-04	Kedai Kopi Mahasiswa	Americano Ice	BEVERAGE	2	10000.00	20000.00	QRIS	SUCCESS	REST_API	2026-11-24 03:44:53.355691	REST_API	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00_valid.json	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00	2026-11-21
TXN-20261121-ZMGCO	2026-11-21 12:29:42	STD-2024-019	Gilang Ramadhan	Teknik Informatika	STALL-03	Ayam Geprek Kampus	Es Lemon Tea	BEVERAGE	1	6000.00	6000.00	QRIS	SUCCESS	REST_API	2026-11-23 11:57:45.864718	REST_API	BATCH-20261123-manual__task54_integration_20261123_valid.json	BATCH-20261123-manual__task54_integration_20261123	BATCH-20261123-manual__task54_integration_20261123	2026-11-21
\.


--
-- Name: dim_canteen_stalls_stall_key_seq; Type: SEQUENCE SET; Schema: gold; Owner: warehouse_user
--

SELECT pg_catalog.setval('gold.dim_canteen_stalls_stall_key_seq', 1, false);


--
-- Name: dim_payment_methods_payment_method_key_seq; Type: SEQUENCE SET; Schema: gold; Owner: warehouse_user
--

SELECT pg_catalog.setval('gold.dim_payment_methods_payment_method_key_seq', 1, false);


--
-- Name: dim_students_student_key_seq; Type: SEQUENCE SET; Schema: gold; Owner: warehouse_user
--

SELECT pg_catalog.setval('gold.dim_students_student_key_seq', 1, false);


--
-- Name: fct_canteen_transactions_transaction_key_seq; Type: SEQUENCE SET; Schema: gold; Owner: warehouse_user
--

SELECT pg_catalog.setval('gold.fct_canteen_transactions_transaction_key_seq', 1, false);


--
-- Name: agg_daily_stall_revenue agg_daily_stall_revenue_pkey; Type: CONSTRAINT; Schema: gold; Owner: warehouse_user
--

ALTER TABLE ONLY gold.agg_daily_stall_revenue
    ADD CONSTRAINT agg_daily_stall_revenue_pkey PRIMARY KEY (date_key, stall_key);


--
-- Name: dim_canteen_stalls dim_canteen_stalls_canteen_stall_id_key; Type: CONSTRAINT; Schema: gold; Owner: warehouse_user
--

ALTER TABLE ONLY gold.dim_canteen_stalls
    ADD CONSTRAINT dim_canteen_stalls_canteen_stall_id_key UNIQUE (canteen_stall_id);


--
-- Name: dim_canteen_stalls dim_canteen_stalls_pkey; Type: CONSTRAINT; Schema: gold; Owner: warehouse_user
--

ALTER TABLE ONLY gold.dim_canteen_stalls
    ADD CONSTRAINT dim_canteen_stalls_pkey PRIMARY KEY (stall_key);


--
-- Name: dim_date dim_date_pkey; Type: CONSTRAINT; Schema: gold; Owner: warehouse_user
--

ALTER TABLE ONLY gold.dim_date
    ADD CONSTRAINT dim_date_pkey PRIMARY KEY (date_key);


--
-- Name: dim_payment_methods dim_payment_methods_payment_method_code_key; Type: CONSTRAINT; Schema: gold; Owner: warehouse_user
--

ALTER TABLE ONLY gold.dim_payment_methods
    ADD CONSTRAINT dim_payment_methods_payment_method_code_key UNIQUE (payment_method_code);


--
-- Name: dim_payment_methods dim_payment_methods_pkey; Type: CONSTRAINT; Schema: gold; Owner: warehouse_user
--

ALTER TABLE ONLY gold.dim_payment_methods
    ADD CONSTRAINT dim_payment_methods_pkey PRIMARY KEY (payment_method_key);


--
-- Name: dim_students dim_students_pkey; Type: CONSTRAINT; Schema: gold; Owner: warehouse_user
--

ALTER TABLE ONLY gold.dim_students
    ADD CONSTRAINT dim_students_pkey PRIMARY KEY (student_key);


--
-- Name: dim_students dim_students_student_id_key; Type: CONSTRAINT; Schema: gold; Owner: warehouse_user
--

ALTER TABLE ONLY gold.dim_students
    ADD CONSTRAINT dim_students_student_id_key UNIQUE (student_id);


--
-- Name: fct_canteen_transactions fct_canteen_transactions_pkey; Type: CONSTRAINT; Schema: gold; Owner: warehouse_user
--

ALTER TABLE ONLY gold.fct_canteen_transactions
    ADD CONSTRAINT fct_canteen_transactions_pkey PRIMARY KEY (transaction_key);


--
-- Name: fct_canteen_transactions fct_canteen_transactions_transaction_id_key; Type: CONSTRAINT; Schema: gold; Owner: warehouse_user
--

ALTER TABLE ONLY gold.fct_canteen_transactions
    ADD CONSTRAINT fct_canteen_transactions_transaction_id_key UNIQUE (transaction_id);


--
-- Name: stg_canteen_transactions stg_canteen_transactions_pkey; Type: CONSTRAINT; Schema: staging; Owner: warehouse_user
--

ALTER TABLE ONLY staging.stg_canteen_transactions
    ADD CONSTRAINT stg_canteen_transactions_pkey PRIMARY KEY (transaction_id);


--
-- Name: agg_daily_stall_revenue agg_daily_stall_revenue_date_key_fkey; Type: FK CONSTRAINT; Schema: gold; Owner: warehouse_user
--

ALTER TABLE ONLY gold.agg_daily_stall_revenue
    ADD CONSTRAINT agg_daily_stall_revenue_date_key_fkey FOREIGN KEY (date_key) REFERENCES gold.dim_date(date_key);


--
-- Name: agg_daily_stall_revenue agg_daily_stall_revenue_stall_key_fkey; Type: FK CONSTRAINT; Schema: gold; Owner: warehouse_user
--

ALTER TABLE ONLY gold.agg_daily_stall_revenue
    ADD CONSTRAINT agg_daily_stall_revenue_stall_key_fkey FOREIGN KEY (stall_key) REFERENCES gold.dim_canteen_stalls(stall_key);


--
-- Name: fct_canteen_transactions fct_canteen_transactions_date_key_fkey; Type: FK CONSTRAINT; Schema: gold; Owner: warehouse_user
--

ALTER TABLE ONLY gold.fct_canteen_transactions
    ADD CONSTRAINT fct_canteen_transactions_date_key_fkey FOREIGN KEY (date_key) REFERENCES gold.dim_date(date_key);


--
-- Name: fct_canteen_transactions fct_canteen_transactions_payment_method_key_fkey; Type: FK CONSTRAINT; Schema: gold; Owner: warehouse_user
--

ALTER TABLE ONLY gold.fct_canteen_transactions
    ADD CONSTRAINT fct_canteen_transactions_payment_method_key_fkey FOREIGN KEY (payment_method_key) REFERENCES gold.dim_payment_methods(payment_method_key);


--
-- Name: fct_canteen_transactions fct_canteen_transactions_stall_key_fkey; Type: FK CONSTRAINT; Schema: gold; Owner: warehouse_user
--

ALTER TABLE ONLY gold.fct_canteen_transactions
    ADD CONSTRAINT fct_canteen_transactions_stall_key_fkey FOREIGN KEY (stall_key) REFERENCES gold.dim_canteen_stalls(stall_key);


--
-- Name: fct_canteen_transactions fct_canteen_transactions_student_key_fkey; Type: FK CONSTRAINT; Schema: gold; Owner: warehouse_user
--

ALTER TABLE ONLY gold.fct_canteen_transactions
    ADD CONSTRAINT fct_canteen_transactions_student_key_fkey FOREIGN KEY (student_key) REFERENCES gold.dim_students(student_key);


--
-- PostgreSQL database dump complete
--

GRANT ALL ON SCHEMA public, staging, gold TO warehouse_user;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA staging, gold TO warehouse_user;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA staging, gold TO warehouse_user;

-- ==============================================================================
-- Initialize isolated experiment schemas & tables in warehouse_exp_db
-- ==============================================================================
\connect warehouse_exp_db
GRANT ALL ON SCHEMA public TO warehouse_user;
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
